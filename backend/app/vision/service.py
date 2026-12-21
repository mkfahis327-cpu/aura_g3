from pathlib import Path

def inspect_image(path: str) -> dict:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("Computer vision is optional. Install opencv-python to enable image inspection.") from exc
    image=cv2.imread(str(Path(path)))
    if image is None: raise ValueError("The uploaded file is not a readable image.")
    height,width=image.shape[:2]
    return {"width":width,"height":height,"channels":int(image.shape[2]) if len(image.shape)>2 else 1,
            "detector":"none","objects":[],"note":"Image dimensions verified; object detection model is not configured."}
