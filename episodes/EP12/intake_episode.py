"""Read EP12 source material without changing originals or submitting tasks."""
from pathlib import Path
from zipfile import ZipFile
from datetime import datetime, timezone
import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[2]
EP = ROOT / 'episodes/EP12'
ASSETS = Path(r'K:\KS4\04_assets\EP12')
SOURCE = next(Path(r'K:\KS4\02_script\E12').glob('*.docx'))
NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    intake = EP / 'intake'
    script = EP / 'script'
    script.mkdir(parents=True, exist_ok=True)
    intake.mkdir(parents=True, exist_ok=True)
    with ZipFile(SOURCE) as z:
        tree = ET.fromstring(z.read('word/document.xml'))
        body = tree.find('w:body', NS)
        if body.findall('w:tbl', NS):
            raise RuntimeError('Source contains tables; inspect before linear extraction')
        paras = [''.join(t.text or '' for t in p.findall('.//w:t', NS))
                 for p in body.findall('w:p', NS)]
        for name in z.namelist():
            if name.startswith('word/media/') and not name.endswith('/'):
                dst = intake / 'embedded' / Path(name).name
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists() and dst.read_bytes() != z.read(name):
                    raise RuntimeError('Existing embedded evidence changed')
                dst.write_bytes(z.read(name))
    target = script / '第12集_记忆里的影子_原段落.txt'
    text = '\n'.join(paras) + '\n'
    if target.exists() and target.read_text(encoding='utf-8') != text:
        raise RuntimeError('Existing extracted script changed; create a new source version')
    target.write_text(text, encoding='utf-8')
    local_source = script / SOURCE.name
    if not local_source.exists():
        shutil.copyfile(SOURCE, local_source)
    assert digest(SOURCE) == digest(local_source)
    write(script / 'SOURCE_MAP.json', {
        'source': str(SOURCE), 'source_sha256': digest(SOURCE),
        'local_source': str(local_source), 'extracted_text': str(target),
        'extracted_sha256': digest(target), 'method': 'OOXML body paragraph text; original wording and empty paragraphs preserved',
        'paragraphs': [{'text_line': i, 'docx_body_paragraph': i, 'text': t} for i, t in enumerate(paras, 1)]})

    candidates = [
        ('科学教室', r'K:\KS4\03_desgin\E12\场景\科学教室.jpg'),
        ('裂空迷你飞机', r'K:\KS4\04_assets\EP10\人物\迷你机器人\裂空\裂空飞机_迷你版.png'),
        ('裂空迷你人形', r'K:\KS4\04_assets\EP11\人物\裂空\裂空_迷你.png'),
        ('裂空巨大飞机', r'K:\KS4\04_assets\EP11\人物\裂空\裂空勇士_飞机形态.jpg'),
        ('裂空持弓机甲', r'K:\KS4\04_assets\EP10\人物\迷你机器人\裂空\裂空大机甲版拿弓箭.png'),
        ('裂空弓形武器', r'K:\KS4\04_assets\EP11\人物\裂空\裂空弓箭.png'),
        ('翼刃机甲', r'K:\KS4\04_assets\EP11\人物\翼刃\翼刃_机甲.jpg'),
        ('人形驾驶室', r'K:\KS4\04_assets\EP11\场景\人形驾驶室.jpg'),
        ('佳欣', r'K:\KS4\04_assets\EP08\人物\佳欣角色模卡.png'),
        ('猎豹超人', r'K:\KS4\04_assets\EP01\人物\主要人物\猎豹超人.png'),
        ('角犀超人', r'K:\KS4\04_assets\EP01\人物\主要人物\角犀超人.png'),
        ('巨猩超人', r'K:\KS4\04_assets\EP01\人物\主要人物\巨猩超人.png'),
        ('灵狐超人', r'K:\KS4\04_assets\EP01\人物\主要人物\灵狐超人.png'),
        ('阿呜书包', r'K:\KS4\04_assets\EP08\道具\啊呜书包.png'),
        ('净化晶石', r'K:\KS4\04_assets\EP08\道具\铠能晶石碎片_净化.png'),
        ('变身手环', r'K:\KS4\04_assets\EP04\道具\阿呜变身手环.png'),
    ]
    rows = []
    all_files = [(p.stem, p, 'EP12') for p in sorted(ASSETS.rglob('*'))
                 if p.is_file() and p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp')]
    all_files += [(name, Path(path), 'SHARED_CANDIDATE') for name, path in candidates]
    for i, (name, p, origin) in enumerate(all_files, 1):
        if not p.is_file():
            rows.append({'index': i, 'name': name, 'path': str(p), 'origin': origin, 'status': 'MISSING'})
            continue
        with Image.open(p) as im:
            w, h = im.size
        rows.append({'index': i, 'name': name, 'path': str(p), 'origin': origin,
                     'bytes': p.stat().st_size, 'sha256': digest(p), 'width': w, 'height': h,
                     'aspect_ratio': round(w / h, 4), 'status': 'UNREVIEWED',
                     'input_review_needed': w > 4096 or h > 4096 or w/h > 2.25 or h/w > 2.25})
    write(intake / 'inventory.json', {'checked_at': datetime.now(timezone.utc).isoformat(), 'source_assets': str(ASSETS),
                                     'reference_review': 'File existence and metadata only; shared candidates not approved for production', 'files': rows})
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 18)
    for batch in range((len(rows) + 7) // 8):
        page = Image.new('RGB', (1440, 1280), '#eeeeee')
        draw = ImageDraw.Draw(page)
        for j, row in enumerate(rows[batch*8:(batch+1)*8]):
            x, y = (j % 2)*720, (j // 2)*320
            if row['status'] != 'MISSING':
                with Image.open(row['path']) as im:
                    im = im.convert('RGBA')
                    bg = Image.new('RGBA', im.size, 'white'); bg.alpha_composite(im)
                    thumb = ImageOps.contain(bg.convert('RGB'), (700, 265))
                    page.paste(thumb, (x + (720-thumb.width)//2, y+5))
            draw.text((x+12, y+273), f"{row['index']:02d} {row['name']}", font=font, fill='black')
            draw.text((x+12, y+296), row['origin'], font=font, fill='#555555')
        page.save(intake / f'contact_sheet_{batch+1:02d}.jpg', quality=88)
    print(json.dumps({'script_paragraphs':len(paras),'ep12_assets':sum(r['origin']=='EP12' for r in rows),
                      'shared_candidates':len(candidates),'contact_sheets':(len(rows)+7)//8,'script':str(target)},ensure_ascii=False))


if __name__ == '__main__':
    main()
