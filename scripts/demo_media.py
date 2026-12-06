import argparse
from hashlib import sha256
from io import BytesIO
from uuid import NAMESPACE_URL, uuid5

from PIL import Image, ImageDraw

from backend.app.db import DATA_DIR, transaction


def evidence_image(number):
    image = Image.new("RGB", (860, 490), "#23343e")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 95, 860, 490), fill="#545d60")
    draw.line((0, 335, 860, 325), fill="#f1d277", width=6)
    draw.rounded_rectangle((240 - number * 22, 175, 635 - number * 16, 305), radius=42, fill="#8eb3ad")
    draw.rounded_rectangle((300, 186, 548, 217), radius=5, fill="#263747")
    draw.ellipse((295, 275, 362, 343), fill="#1b2428")
    draw.ellipse((505, 275, 572, 343), fill="#1b2428")
    draw.rectangle((373, 257, 473, 284), fill="#224983")
    draw.text((396, 263), "A8DE01", fill="white")
    draw.text((34, 33), f"TRAFFIC COURSE DEMO / CAMERA {number:02d} / GENERATED SAMPLE", fill="white")
    draw.text((34, 445), "Synthetic evidence for classroom testing", fill="white")
    output = BytesIO()
    image.save(output, "PNG", optimize=True)
    return output.getvalue()


def install_media(link_seed=False):
    directory = DATA_DIR / "demo"
    directory.mkdir(parents=True, exist_ok=True)
    for number in (1, 2):
        content = evidence_image(number)
        name = f"demo-capture-{number}.png"
        (directory / name).write_bytes(content)
        if not link_seed:
            continue
        storage_key = uuid5(NAMESPACE_URL, f"traffic-course:{name}").hex
        destination = DATA_DIR / "uploads" / storage_key
        destination.parent.mkdir(exist_ok=True)
        destination.write_bytes(content)
        with transaction() as db:
            db.execute(
                """INSERT IGNORE INTO uploads (uploader_id,original_name,storage_key,mime,byte_size,digest)
                   VALUES (2,%s,%s,'image/png',%s,%s)""",
                (name, storage_key, len(content), sha256(content).hexdigest()),
            )
            db.execute(
                """INSERT IGNORE INTO intake_evidence (intake_id,upload_id)
                   SELECT i.id,u.id FROM violation_intakes i JOIN violations v ON v.intake_id=i.id
                   JOIN uploads u ON u.storage_key=%s WHERE v.violation_no IN ('V-DEMO-PARK','V-DEMO-LIGHT','V-DEMO-FEE')""",
                (storage_key,),
            )
    return directory


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--link-seed", action="store_true", help="将虚构图片挂到 SQL 中的预置违章")
    args = parser.parse_args()
    print(install_media(args.link_seed))
