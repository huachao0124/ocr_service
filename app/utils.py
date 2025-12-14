import numpy as np
import cv2
import math
cv2.setNumThreads(1)

def generate_bbox(keys, label, score, scales):
    label_num = len(keys)
    bboxes = []
    scores = []
    for index in range(1, label_num):
        i = keys[index]
        ind = (label == i)
        #ind_np = ind.data.cpu().numpy()
        #points = np.array(np.where(ind_np)).transpose((1, 0))
        #if points.shape[0] < 100:
        if ind.sum() < 100:
            #label[ind] = 0
            continue
        score_i = score[ind].mean().item()
        if score_i < 0.6:
            #label[ind] = 0
            continue

        binary = np.zeros(label.shape, dtype='uint8')
        binary[ind] = 1
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        bbox = contours[0] * scales
        bbox = bbox.astype('int32')
        bboxes.append(bbox.reshape(-1).tolist())
        scores.append(score_i)
    return bboxes, scores