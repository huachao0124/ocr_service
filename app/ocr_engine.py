import onnxruntime as ort
import numpy as np
import cv2
import math
from collections import Counter

class OCREngine:
    def __init__(self, model_det_path, model_cls_path, model_rec_path, 
                 char_dict_path, use_gpu=False):
        """初始化 OCR 引擎"""
        self.use_gpu = use_gpu
        
        # 配置
        self.label_list = ['E', 'R180', 'H', 'V']
        self.base_ratio = [2, 4, 7, 11, 16, 22]
        self.base_shape = [[32, 64], [32, 128], [32, 224], [32, 352], [32, 512], [32, 704]]
        
        # 加载字符字典
        self.char_dict = self._load_char_dict(char_dict_path)
        
        # 创建 ONNX 会话
        self.session_det, self.session_cls, self.session_rec = self._create_sessions(
            model_det_path, model_cls_path, model_rec_path
        )
        print("OCR 引擎初始化完成")
    
    def _load_char_dict(self, path):
        """加载字符字典"""
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        char_dict = {}
        for i, line in enumerate(lines):
            char_dict[i + 1] = line.strip()
        char_dict[len(lines) + 1] = ' '
        return char_dict
    
    def _create_sessions(self, det_path, cls_path, rec_path):
        """创建 ONNX 推理会话"""
        session_options = ort.SessionOptions()
        session_options.intra_op_num_threads = 4
        session_options.inter_op_num_threads = 4
        
        if self.use_gpu:
            providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
        else:
            providers = ['CPUExecutionProvider']
        
        try:
            session_det = ort.InferenceSession(det_path, sess_options=session_options, providers=providers)
            session_cls = ort.InferenceSession(cls_path, sess_options=session_options, providers=providers)
            session_rec = ort.InferenceSession(rec_path, sess_options=session_options, providers=providers)
            print(f"模型加载成功，使用: {session_det.get_providers()}")
        except Exception as e:
            print(f"GPU 加载失败，回退到 CPU: {e}")
            providers = ['CPUExecutionProvider']
            session_det = ort.InferenceSession(det_path, sess_options=session_options, providers=providers)
            session_cls = ort.InferenceSession(cls_path, sess_options=session_options, providers=providers)
            session_rec = ort.InferenceSession(rec_path, sess_options=session_options, providers=providers)
        
        return session_det, session_cls, session_rec
    
    def recognize(self, img):
        """
        执行 OCR 识别
        
        Args:
            img: BGR 格式的 numpy 数组
            
        Returns:
            dict: 识别结果
        """
        h, w = img.shape[:2]
        
        # 切分大图
        if max(h, w) > 3000 and max(h, w) / min(h, w) > 5:
            imgs, pos = self._cut_image(img)
        else:
            imgs = [img]
            pos = [[0, 0]]
        
        # 检测
        crop_imgs, min_rects, det_scores = self._det_infer(imgs, pos, min_size=640, max_size=960)
        
        result = {
            "text": "",
            "boxes": [],
            "texts": [],
            "scores": [],
            "avg_angle": 0
        }
        
        if len(crop_imgs) == 0:
            return result
        
        # 分类
        out_imgs, pred_list, score_list, vertical_flags = self._cls_infer(crop_imgs)
        
        # 识别
        texts, scores = self._rec_infer(out_imgs)
        
        # 合并结果
        output_texts, filtered_min_rects, filtered_texts, filtered_scores, \
        filtered_vertical_flags, filtered_cls_pred = self._merge_texts(
            texts, scores, min_rects, det_scores, vertical_flags, pred_list, score_thresh=0.4
        )
        
        # 重排序点
        new_filtered_min_rects, angles, avg_angle = self._reorder_point(
            filtered_min_rects, filtered_vertical_flags, filtered_cls_pred
        )
        
        # 构建返回结果
        result["text"] = output_texts
        result["avg_angle"] = float(avg_angle) if avg_angle else 0
        
        for i, (text, rect, score) in enumerate(zip(filtered_texts, new_filtered_min_rects, filtered_scores)):
            result["boxes"].append({
                "points": rect.tolist() if isinstance(rect, np.ndarray) else rect,
                "text": text,
                "score": float(score)
            })
            result["texts"].append(text)
            result["scores"].append(float(score))
        
        return result

    # ==================== 工具方法 ====================
    
    def _cut_image(self, img):
        """切分大图"""
        h, w = img.shape[:2]
        if h > w:
            num_slices = math.ceil(h / w)
            slice_h = math.ceil(h / num_slices)
            imgs, pos = [], []
            for i in range(num_slices):
                start = i * slice_h
                end = min((i + 1) * slice_h, h)
                imgs.append(img[start:end, :, ...])
                pos.append([0, start])
        else:
            num_slices = math.ceil(w / h)
            slice_w = math.ceil(w / num_slices)
            imgs, pos = [], []
            for i in range(num_slices):
                start = i * slice_w
                end = min((i + 1) * slice_w, w)
                imgs.append(img[:, start:end, ...])
                pos.append([start, 0])
        return imgs, pos

    def _scale_aligned_v2(self, img, min_size=640, max_size=960):
        """缩放图片到指定大小，对齐到32"""
        h, w = img.shape[:2]
        scale = min_size / min(h, w)
        if max(h, w) * scale > max_size:
            scale = max_size / max(h, w)
        new_h = int(h * scale)
        new_w = int(w * scale)
        # 对齐到 32
        new_h = max(32, (new_h // 32) * 32)
        new_w = max(32, (new_w // 32) * 32)
        img_resized = cv2.resize(img, (new_w, new_h))
        scale_h = new_h / h
        scale_w = new_w / w
        return img_resized, scale_h, scale_w

    # ==================== 检测推理 ====================
    
    def _det_infer(self, imgs, pos, min_size=640, max_size=960):
        """文本检测推理"""
        crop_imgs = []
        min_rects = []
        det_scores = []
        
        for img, start_pos in zip(imgs, pos):
            H, W = img.shape[:2]
            img_scaled, scale_h, scale_w = self._scale_aligned_v2(img, min_size, max_size)
            new_H, new_W = img_scaled.shape[:2]
            
            # 转换维度：HWC -> CHW -> NCHW，保持 uint8
            img_input = img_scaled.transpose(2, 0, 1)
            img_input = np.expand_dims(img_input, axis=0)
            # 不转换类型，保持 uint8
            
            # 推理
            output = self.session_det.run(None, {'input': img_input})
            kernels, score_maps = output[0], output[1]
            
            # 后处理获取边界框
            bboxes, scores = self._det_postprocess(
                kernels, score_maps, 
                img_size=(new_H, new_W),
                scale_w=scale_w, 
                scale_h=scale_h
            )
            
            for bbox, score in zip(bboxes, scores):
                poly_ori = np.array(bbox, dtype=np.int32).reshape(-1, 2)
                if poly_ori.shape[0] < 3:
                    continue
                
                # 获取最小外接矩形
                rect = cv2.minAreaRect(poly_ori)
                box = cv2.boxPoints(rect)
                box = np.intp(box)
                src_pts = self._order_points(box.astype("float32"))
                
                # 透视变换裁剪
                W_rect, H_rect = self._compute_box_wh(src_pts)
                W_rect, H_rect = int(round(W_rect)), int(round(H_rect))
                if W_rect <= 0 or H_rect <= 0:
                    continue
                
                dst_pts = np.array([[0, 0], [W_rect-1, 0], [W_rect-1, H_rect-1], [0, H_rect-1]], dtype="float32")
                M = cv2.getPerspectiveTransform(src_pts, dst_pts)
                crop_img = cv2.warpPerspective(img, M, (W_rect, H_rect))
                
                # 调整坐标（加上偏移）
                src_pts_adj = src_pts + np.array(start_pos)
                crop_img = cv2.cvtColor(crop_img, cv2.COLOR_BGR2RGB)
                
                crop_imgs.append(crop_img)
                min_rects.append(src_pts_adj)
                det_scores.append(score)
        
        return crop_imgs, min_rects, det_scores

    def _det_postprocess(self, kernels, score_maps, img_size, scale_w, scale_h):
        """检测后处理 - 纯 numpy/cv2 实现，避免 PyTorch 类型问题"""
        bboxes = []
        scores = []
        
        # 确保是 Python int
        new_H, new_W = int(img_size[0]), int(img_size[1])
        
        for kernel, score_map in zip(kernels, score_maps):
            # kernel: (H, W), score_map: (1, H, W) 或 (H, W)
            if score_map.ndim == 3:
                score_map = score_map[0]
            
            # 二值化
            binary = (kernel > 0).astype(np.uint8)
            
            # 连通域分析
            num_labels, labels = cv2.connectedComponents(binary)
            
            # 上采样 score_map 到原图大小
            score_map_resized = cv2.resize(score_map, (new_W, new_H), interpolation=cv2.INTER_LINEAR)
            
            # 上采样 labels 到原图大小
            labels_resized = cv2.resize(labels.astype(np.float32), (new_W, new_H), interpolation=cv2.INTER_NEAREST).astype(np.int32)
            
            # 膨胀操作
            kernel_dilate = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
            labels_dilated = cv2.dilate(labels_resized.astype(np.uint8), kernel_dilate)
            
            # 提取每个连通域
            for i in range(1, num_labels):
                mask = (labels_dilated == i)
                if mask.sum() < 10:
                    continue
                
                # 计算得分
                score_region = score_map_resized[mask]
                if len(score_region) == 0:
                    continue
                score = float(np.mean(score_region))
                if score < 0.5:
                    continue
                
                # 找轮廓
                mask_uint8 = mask.astype(np.uint8) * 255
                contours, _ = cv2.findContours(mask_uint8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                
                if not contours:
                    continue
                
                contour = max(contours, key=cv2.contourArea)
                if cv2.contourArea(contour) < 10:
                    continue
                
                # 获取边界框点，并缩放回原图坐标
                points = contour.reshape(-1, 2).astype(np.float32)
                points[:, 0] = points[:, 0] / scale_w
                points[:, 1] = points[:, 1] / scale_h
                
                bboxes.append(points)
                scores.append(score)
        
        return bboxes, scores

    # ==================== 分类推理 ====================
    
    def _cls_infer(self, crop_imgs):
        """方向分类推理"""
        if not crop_imgs:
            return [], [], [], []
        
        input_name = self.session_cls.get_inputs()[0].name
        
        batch_imgs = [self._cls_resize_img(crop_img) for crop_img in crop_imgs]
        batch = np.stack(batch_imgs, axis=0).astype(np.float32)
        
        results = self.session_cls.run(None, {input_name: batch})
        preds = results[0]
        scores = results[1] if len(results) > 1 else np.ones(len(preds))
        
        # 确保 preds 和 scores 是正确的形状
        if isinstance(preds, np.ndarray) and preds.ndim == 2:
            preds = np.argmax(preds, axis=1)
        
        # 统计高置信度的众数类别
        high_conf_preds = [int(pred) for pred, score in zip(preds, scores) if float(score) >= 0.9]
        if high_conf_preds:
            most_common_pred = Counter(high_conf_preds).most_common(1)[0][0]
        else:
            most_common_pred = 0
        
        final_preds = [int(pred) if float(score) >= 0.9 else most_common_pred for pred, score in zip(preds, scores)]
        
        out_imgs = []
        pred_list = []
        score_list = []
        vertical_flags = []
        
        for pred, crop_img, score in zip(final_preds, crop_imgs, scores):
            h, w = crop_img.shape[:2]
            vertical_flag = False
            if h > 1.5 * w:
                crop_img = cv2.rotate(crop_img, cv2.ROTATE_90_COUNTERCLOCKWISE)
                vertical_flag = True
            
            if pred == 0:  # E - 正常
                out_img = crop_img
            elif pred == 1:  # R180 - 旋转180度
                out_img = cv2.rotate(crop_img, cv2.ROTATE_180)
            elif pred == 2:  # H - 水平翻转
                out_img = cv2.flip(crop_img, 1)
            elif pred == 3:  # V - 垂直翻转
                out_img = cv2.flip(crop_img, 0)
            else:
                out_img = crop_img
            
            out_imgs.append(out_img)
            pred_list.append(self.label_list[pred] if pred < len(self.label_list) else 'E')
            score_list.append(float(score))
            vertical_flags.append(vertical_flag)
        
        return out_imgs, pred_list, score_list, vertical_flags

    def _cls_resize_img(self, img, image_shape=(32, 320)):
        """分类预处理"""
        h, w = img.shape[:2]
        if h > 1.5 * w:
            img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
            h, w = img.shape[:2]
        
        imgH, imgW = image_shape
        ratio = w / h
        new_w = min(int(np.ceil(imgH * ratio)), imgW)
        
        resized = cv2.resize(img, (new_w, imgH))
        
        if new_w < imgW:
            pad_img = np.zeros((imgH, imgW, 3), dtype=np.uint8)
            pad_img[:, :new_w, :] = resized
            resized = pad_img
        else:
            resized = resized[:, :imgW, :]
        
        return resized.transpose(2, 0, 1)  # HWC -> CHW

    # ==================== 识别推理 ====================
    
    def _rec_infer(self, crop_imgs):
        """文字识别推理"""
        if not crop_imgs:
            return [], []
        
        buckets = self._rec_data_preprocess_buckets(crop_imgs)
        results = {}
        
        for bucket in buckets:
            if not bucket:
                continue
            
            idxs, imgs = zip(*bucket)
            imgs = np.stack(imgs, axis=0)
            imgs = imgs.transpose(0, 3, 1, 2).astype(np.float32)  # NHWC -> NCHW
            
            outputs = self.session_rec.run(None, {'input': imgs})
            preds = outputs[0]
            probs = outputs[1] if len(outputs) > 1 else None
            
            for i, pred in enumerate(preds):
                if probs is not None:
                    prob = probs[i]
                    non_blank_mask = pred != 0
                    if np.sum(non_blank_mask) > 0:
                        score = float(np.mean(prob[non_blank_mask]))
                    else:
                        score = 0.0
                else:
                    score = 1.0
                
                text = self._ctc_decode(pred)
                results[idxs[i]] = (text, score)
        
        texts, scores = [], []
        for i in range(len(crop_imgs)):
            text, score = results.get(i, ("", 0.0))
            texts.append(text)
            scores.append(score)
        
        return texts, scores

    def _rec_data_preprocess_buckets(self, crop_imgs):
        """识别预处理分桶"""
        buckets = [[] for _ in range(len(self.base_ratio))]
        
        for idx, crop_img in enumerate(crop_imgs):
            h, w = crop_img.shape[:2]
            if h > 1.5 * w:
                crop_img = cv2.rotate(crop_img, cv2.ROTATE_90_COUNTERCLOCKWISE)
                h, w = crop_img.shape[:2]
            
            ratio = w / h if h > 0 else 1
            bucket_idx = len(self.base_ratio) - 1
            for i, r in enumerate(self.base_ratio):
                if ratio <= r:
                    bucket_idx = i
                    break
            
            imgH, imgW = self.base_shape[bucket_idx]
            img_resized = self._resize_and_pad(crop_img, imgH, imgW)
            buckets[bucket_idx].append((idx, img_resized))
        
        return buckets

    def _resize_and_pad(self, img, imgH, imgW):
        """缩放并填充到指定大小"""
        h, w = img.shape[:2]
        ratio = w / h if h > 0 else 1
        resized_w = int(np.ceil(imgH * ratio))
        
        if resized_w <= imgW:
            resized = cv2.resize(img, (resized_w, imgH))
            if resized_w < imgW:
                pad_img = np.full((imgH, imgW, 3), 127, dtype=np.uint8)
                pad_img[:, :resized_w, :] = resized
                resized = pad_img
        else:
            resized_h = int(np.ceil(imgW / ratio))
            resized = cv2.resize(img, (imgW, resized_h))
            if resized_h < imgH:
                pad_img = np.full((imgH, imgW, 3), 127, dtype=np.uint8)
                pad_img[:resized_h, :, :] = resized
                resized = pad_img
        
        return resized

    def _ctc_decode(self, preds):
        """CTC 解码"""
        text_list = []
        prev = 0
        for p in preds:
            p = int(p)
            if p != 0 and p != prev:
                char = self.char_dict.get(p, '')
                text_list.append(char)
            prev = p
        return ''.join(text_list)

    # ==================== 后处理方法 ====================
    
    def _order_points(self, pts):
        """排序四边形顶点：左上、右上、右下、左下"""
        rect = np.zeros((4, 2), dtype="float32")
        s = pts.sum(axis=1)
        diff = np.diff(pts, axis=1).flatten()
        rect[0] = pts[np.argmin(s)]   # 左上
        rect[2] = pts[np.argmax(s)]   # 右下
        rect[1] = pts[np.argmin(diff)] # 右上
        rect[3] = pts[np.argmax(diff)] # 左下
        return rect

    def _compute_box_wh(self, box):
        """计算框的宽高"""
        w1 = np.linalg.norm(box[0] - box[1])
        w2 = np.linalg.norm(box[2] - box[3])
        width = (w1 + w2) / 2.0
        h1 = np.linalg.norm(box[1] - box[2])
        h2 = np.linalg.norm(box[3] - box[0])
        height = (h1 + h2) / 2.0
        return width, height

    def _merge_texts(self, texts, scores, min_rects, det_scores, vertical_flags, pred_list, score_thresh=0.6):
        """合并文本行"""
        results = []
        filtered_texts = []
        filtered_scores = []
        filtered_min_rects = []
        filtered_vertical_flags = []
        filtered_pred_list = []
        
        for text, score, rect, det_score, vertical_flag, pred in zip(
            texts, scores, min_rects, det_scores, vertical_flags, pred_list):
            if score < score_thresh:
                continue
            
            rect = np.array(rect)
            center_y = rect[:, 1].mean()
            height = (np.linalg.norm(rect[0] - rect[3]) + np.linalg.norm(rect[1] - rect[2])) / 2
            ymin, ymax = rect[:, 1].min(), rect[:, 1].max()
            start_x = rect[:, 0].min()
            
            results.append({
                'text': text, 'center_y': center_y, 'height': height,
                'ymin': ymin, 'ymax': ymax, 'start_x': start_x
            })
            filtered_texts.append(text)
            filtered_scores.append(score)
            filtered_min_rects.append(rect)
            filtered_vertical_flags.append(vertical_flag)
            filtered_pred_list.append(pred)
        
        if not results:
            return "", [], [], [], [], []
        
        # 按 y 中心排序
        sorted_indices = sorted(range(len(results)), key=lambda i: results[i]['center_y'])
        
        # 分行
        lines = []
        for idx in sorted_indices:
            r = results[idx]
            assigned = False
            for line in lines:
                r0 = results[line[0]]
                overlap = max(0, min(r['ymax'], r0['ymax']) - max(r['ymin'], r0['ymin']))
                min_height = (r['height'] + r0['height']) / 2.0
                if overlap > 0.5 * min_height:
                    line.append(idx)
                    assigned = True
                    break
            if not assigned:
                lines.append([idx])
        
        # 每行内按 x 排序并合并
        merged_texts = []
        for line in lines:
            line.sort(key=lambda i: results[i]['start_x'])
            merged_texts.append('\t'.join([results[i]['text'] for i in line]))
        
        output_text = '\n'.join(merged_texts)
        return output_text, filtered_min_rects, filtered_texts, filtered_scores, filtered_vertical_flags, filtered_pred_list

    def _reorder_point(self, boxes, oris, filtered_cls_pred):
        """根据分类结果重排序点"""
        new_boxes = []
        angles = []
        
        for box, ori, cls_pred in zip(boxes, oris, filtered_cls_pred):
            box = np.array(box)
            if cls_pred == 'E':
                new_box = box if not ori else np.array([box[1], box[2], box[3], box[0]])
            elif cls_pred == 'R180':
                new_box = np.array([box[2], box[3], box[0], box[1]]) if not ori else np.array([box[3], box[0], box[1], box[2]])
            elif cls_pred == 'H':
                new_box = np.array([box[1], box[0], box[3], box[2]]) if not ori else np.array([box[2], box[1], box[0], box[3]])
            else:  # V
                new_box = np.array([box[3], box[2], box[1], box[0]]) if not ori else np.array([box[0], box[3], box[2], box[1]])
            
            # 计算角度
            left_mid = (new_box[0] + new_box[3]) / 2
            right_mid = (new_box[1] + new_box[2]) / 2
            vec = right_mid - left_mid
            angle = np.degrees(np.arctan2(vec[1], vec[0]))
            
            angles.append(angle)
            new_boxes.append(new_box)
        
        # 平均角度
        if angles:
            angles_rad = np.deg2rad(angles)
            avg_rad = np.arctan2(np.sin(angles_rad).mean(), np.cos(angles_rad).mean())
            avg_angle = (np.degrees(avg_rad) + 360) % 360
        else:
            avg_angle = 0
        
        return new_boxes, angles, avg_angle