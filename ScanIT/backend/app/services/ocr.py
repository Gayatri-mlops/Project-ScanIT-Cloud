"""Optional EasyOCR, with local Tesseract fallback. No image is persisted."""
from __future__ import annotations
import io, shutil, subprocess
from functools import lru_cache
from PIL import Image, ImageOps, UnidentifiedImageError

class OCRUnavailable(RuntimeError): pass

@lru_cache(maxsize=1)
def _reader():
    import easyocr
    return easyocr.Reader(['en'],gpu=False)

def is_available():
    try:import easyocr;return True
    except Exception:return shutil.which('tesseract') is not None

def _reading_order(results):
    lines=[]
    for box, txt, conf in results:
        y=sum(p[1] for p in box)/4; x=min(p[0] for p in box)
        line=next((l for l in lines if abs(l[0]-y)<15),None)
        if line is None:lines.append([y,[(x,txt)]])
        else:line[1].append((x,txt))
    return ' '.join(' '.join(t for _,t in sorted(items)) for _,items in sorted(lines))

def estimate_skew(gray):
    import cv2, numpy as np
    # Dominant long near-horizontal lines (synthetic label text); fallback 0.
    _,th=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    lines=cv2.HoughLinesP(th,1,np.pi/180,threshold=90,minLineLength=70,maxLineGap=15)
    if lines is None:return 0.0
    angles=[]
    for x1,y1,x2,y2 in lines[:,0,:]:
        angle=float(__import__('math').degrees(__import__('math').atan2(y2-y1,x2-x1)))
        if -20<angle<20:angles.append(angle)
    return float(__import__('numpy').median(angles)) if angles else 0.0

def read_label(data:bytes) -> str:
    if not data or len(data)>8*1024*1024:raise ValueError('Image must be 1 byte to 8 MB')
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.width*source.height>24_000_000:raise ValueError('Image resolution too large')
            if source.format not in {'JPEG','PNG','WEBP'}:raise ValueError('JPEG, PNG or WebP only')
            img=ImageOps.exif_transpose(source).convert('RGB')
    except (UnidentifiedImageError,OSError) as e:raise ValueError('Invalid image') from e
    if not shutil.which('tesseract'):
        try:
            import numpy as np
            results=_reader().readtext(np.asarray(img),detail=1,paragraph=False)
            result=_reading_order(results)
            if result.strip():return result
        except (ImportError,ModuleNotFoundError):pass
        except Exception:
            # If EasyOCR can't load models, try the offline fallback.
            pass
    import os, tempfile
    from pathlib import Path
    binary = shutil.which('tesseract')
    if not binary:
        for root in (os.getenv('ProgramFiles'), os.getenv('ProgramFiles(x86)'), os.getenv('LOCALAPPDATA')):
            if root:
                candidate = Path(root) / 'Tesseract-OCR' / 'tesseract.exe'
                if candidate.is_file():
                    binary = str(candidate)
                    break
    if not binary:
        raise OCRUnavailable('Tesseract not found. Install Tesseract OCR.')
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'label.png')
        img.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
        img.convert('L').save(path)
        try:
            p = subprocess.run([binary, path, 'stdout', '-l', 'eng', '--psm', '6'], capture_output=True, timeout=90, env=dict(os.environ, OMP_THREAD_LIMIT='1'))
        except subprocess.TimeoutExpired as e:
            raise OCRUnavailable('OCR timed out. Try a smaller, clearer image.') from e
        except OSError as e:
            raise OCRUnavailable('Tesseract could not start. Check its installation.') from e
        if p.returncode != 0:
            raise OCRUnavailable('Tesseract failed. Check English language data and installation.')
        try:
            text = p.stdout.decode('utf-8-sig').strip()
        except UnicodeDecodeError as e:
            raise OCRUnavailable('OCR returned invalid text. Try another image.') from e
    if not text:raise ValueError('No readable text found. Try a clearer photo.')
    return text
