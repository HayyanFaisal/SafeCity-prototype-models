import cv2

# Store selected points
points = []

def click_event(event, x, y, flags, params):
    if event == cv2.EVENT_LBUTTONDOWN:
        points.append((x, y))
        # (x, y) automatically maps to original image pixel coordinates!
        print(f"Point {len(points)}: ({x}, {y})")
        
        # Draw a small circle on selected point
        cv2.circle(img, (x, y), 5, (0, 0, 255), -1)
        cv2.imshow('Image', img)
        
        if len(points) == 4:
            print("4 Points Collected:", points)

# Load the image
img = cv2.imread('frame.png')

# 1. Create a resizable window
cv2.namedWindow('Image', cv2.WINDOW_NORMAL)

# 2. Resize the window to fit your monitor screen (e.g., 1280x720 or 1024x576)
cv2.resizeWindow('Image', 1280, 720)

cv2.imshow('Image', img)
cv2.setMouseCallback('Image', click_event)
cv2.waitKey(0)
cv2.destroyAllWindows()