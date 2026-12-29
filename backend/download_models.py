from pathlib import Path
import hashlib
import httpx

models = Path(__file__).resolve().parent / "models"
models.mkdir(exist_ok=True)
files = {
    "face_detection_yunet_2023mar.onnx": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "face_recognition_sface_2021dec.onnx": "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}
for name, digest in files.items():
    path = models / name
    repo = name.rsplit("_", 1)[0]
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        continue
    response = httpx.get(f"https://huggingface.co/opencv/{repo}/resolve/main/{name}",
                         follow_redirects=True, timeout=120)
    if response.status_code != 200 or hashlib.sha256(response.content).hexdigest() != digest:
        raise RuntimeError(f"Model verification failed for {name} ({response.status_code})")
    path.write_bytes(response.content)
    print(name, "verified")
