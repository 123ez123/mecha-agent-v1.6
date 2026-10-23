"""Freeze source, reviewed assets and an episode-specific state baseline."""
from pathlib import Path
import hashlib, json, math, sys
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mecha_tools import pipeline as P
from mecha_tools.script_parser import norm

EP = ROOT / 'episodes/EP12'
RUN = 'EP12_PRODUCTION_V1'
DIR = ROOT / 'output/runs' / RUN


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    source = EP/'script/第12集_记忆里的影子_原段落.txt'
    lines = source.read_text(encoding='utf-8').splitlines()
    out, mapping = [], []
    for n, text in enumerate(lines, 1):
        parts = [text]
        if n == 210:
            spoken = text.split('：', 1)[1]
            chunks = ['我明白了！源能晶石根本不在那只晶兽体内！',
                      '是那个遥控器，晶兽只是它遥控的一具躯壳。',
                      '遥控器不毁掉，那只无人机晶兽就能不断复活！']
            assert ''.join(chunks) == spoken
            parts = ['阿呜：'+s for s in chunks]
        for i, part in enumerate(parts):
            out.append(part)
            mapping.append({'line':len(out),'source_paragraph':n,'part':i+1,'text':part})
    script = EP/'script/第12集_记忆里的影子_制作文本.txt'
    text='\n'.join(out)+'\n'
    if script.exists():
        assert script.read_text(encoding='utf-8') == text
    script.write_text(text, encoding='utf-8')
    save(EP/'script/PRODUCTION_SOURCE_MAP.json', {'source':str(source),'production':str(script),
        'changes':'仅将源段落210按原句标点拆为三条说话者相同的连续台词；其他段落逐字保留',
        'dialogue_join_exact':True,'lines':mapping})

    inv=json.loads((EP/'intake/inventory.json').read_text(encoding='utf-8'))['files']
    teacher=json.loads((EP/'intake/TEACHER_ASSET.json').read_text(encoding='utf-8'))
    rows={r['index']:r for r in inv}
    rows[34]={'name':'科学老师','path':teacher['local_file'],'origin':'GENERATED_EP12'}
    selected=[1,2,3,4,5,6,9,10,11,12,13,14,15,16,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34]
    assetdir=EP/'assets/input_ready';assetdir.mkdir(parents=True,exist_ok=True)
    assets={}
    for i in selected:
        row=rows[i]; src=Path(row['path']); dst=assetdir/f'A{i:02d}_{row["name"]}.png'
        with Image.open(src) as im:
            rgba=im.convert('RGBA');bg=Image.new('RGBA',rgba.size,'white');bg.alpha_composite(rgba)
            im=bg.convert('RGB')
            w,h=im.size
            im.thumbnail((4096,4096),Image.Resampling.LANCZOS)
            w,h=im.size
            # Technical transport copy only: preserve content, add white padding.
            if w/h>2.25:
                im=ImageOps.expand(im,border=(0,(math.ceil(w/2.25)-h)//2+1,0,(math.ceil(w/2.25)-h)//2+1),fill='white')
            elif h/w>2.25:
                im=ImageOps.expand(im,border=((math.ceil(h/2.25)-w)//2+1,0,(math.ceil(h/2.25)-w)//2+1,0),fill='white')
            if not dst.exists(): im.save(dst)
        assets[str(i)]={'name':row['name'],'path':str(dst),'source_path':str(src),
                        'sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),
                        'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
                        'operation':'等比缩小/必要时白色补边；未重绘源资产', 'origin':row['origin']}
    save(EP/'assets/ASSET_LINEAGE.json',assets)
    # code, state id, appearance, height, source asset, required identity tokens
    definitions=[
      ('A','阿呜::普通儿童形态','棕色刺状短发，白色无袖连帽衫罩蓝色上衣，蓝色短裤，红白运动鞋，左腕红金变身手环',1.4,6,['阿呜','棕色','白色','手环']),
      ('D','大彪::学生','圆脸寸头壮实男孩，黄色短袖印白色图案，深蓝短裤，灰白运动鞋',1.45,3,['大彪','黄色','短裤']),
      ('X','小智::学生','棕色卷翘短发瘦男孩，圆框眼镜，白衬衫，棕色领带与背带，深色长裤',1.35,4,['小智','眼镜','白色']),
      ('T','老师::科学老师','深棕短发成年男老师，细框眼镜，浅蓝挽袖衬衫，深蓝长裤，棕色平底鞋',1.75,34,['老师','眼镜','浅蓝']),
      ('C','同学::学生群像','小学男女同学，儿童身高，现代便服；路人图仅取儿童形象',1.35,5,['同学','儿童']),
      ('J','佳欣::学生','橙色齐肩短发女孩，粉色心形图案长袖上衣，深蓝长裤，棕鞋',1.35,26,['佳欣','橙色','粉色']),
      ('L','裂空::迷你人形态','20cm橙白金色迷你机甲，青色目镜，橙色翼肩，白色四肢，固定硬面甲没有嘴巴',.2,20,['裂空','橙','青色','机甲']),
      ('F','裂空::迷你飞机','20cm橙白色迷你飞机，尖鼻白色机头，橙翼、青色驾驶窗，固定机头没有嘴巴',.2,19,['裂空','橙白色','机翼']),
      ('P','裂空::巨大飞机','20m巨大橙白金机械飞机，尖锐白色机头，橙色机翼，青色能量线，机翼铰链与尾喷口',20,21,['裂空','橙白','机翼']),
      ('M','裂空::人形机甲','20m橙白金人形机甲，青色目镜，橙色翼肩与白色腿甲，背部机械翼；固定面甲没有嘴巴；右手弓形武器',20,22,['裂空','橙','弓','机甲']),
      ('H','阿呜::狮牙超人形态','20m狮牙超人红金头盔与红金装甲，黑色贴身战衣，青色目镜和胸口能量纹；封闭面罩保持固定',20,1,['狮牙超人','红金','黑色']),
      ('B','游隼晶兽::巨大机械猛禽','20m巨大黑灰红机械猛禽，分叉头冠、紫色目镜与胸口核心，黑色翼甲和红色甲缘，双翼上的环状动力结构；固定喙形面甲没有嘴巴',20,2,['游隼晶兽','黑','红','紫色']),
      ('Y','翼刃::人形机甲','20m蓝紫金修长机甲，尖角头冠，青色胸口核心，折叠翼甲；固定面甲没有嘴巴',20,24,['翼刃','蓝紫','青色']),
      ('Q','猎豹超人::闪回战士','20m橙黑装甲英雄，橙色猫科头盔、黑色封闭面罩、蓝色目镜与圆形胸核',20,27,['猎豹超人','橙','黑色']),
      ('R','角犀超人::闪回战士','20m黄色装甲英雄，犀角头盔，黑色封闭面罩与贴身战衣，圆形胸核',20,28,['角犀超人','黄色','黑色']),
      ('G','巨猩超人::闪回战士','20m蓝白绿装甲英雄，方形蓝色头盔，绿色目镜，宽大前臂，黑色贴身战衣',20,29,['巨猩超人','蓝','绿色']),
      ('V','灵狐超人::闪回战士','20m粉白黑装甲英雄，粉色狐耳头盔与青色胸核，固定封闭面罩',20,30,['灵狐超人','粉','黑']),
      ('U','超级1号::无人机','40cm橙白色学生组装无人机，白色尖机头与橙色机翼；没有意识，不是裂空',.4,15,['超级1号','橙白色','无人机']),
      ('E','游隼::无人机','40cm黑红色无人机，灰黑机身、红色翼面、单尖机头；小智组装，变异前无表情',.4,11,['游隼','黑红色','无人机']),
      ('Z','火烈鸟::无人机','40cm黑红色无人机，红色尾翼与双环动力结构；大彪组装，普通物体没有意识',.4,13,['火烈鸟','黑红色','无人机'])
    ]
    states={}; specs={}
    for code,sid,desc,h,i,tokens in definitions:
        ch,form=sid.split('::')
        provisional=code in ('D','X','T','C','J','U','E','Z')
        state={'character':ch,'form':form,'aliases':(['狮牙超人'] if code=='H' else [ch]),
               'identity':{'value':desc,'source':'当前参考图；科学老师为用户授权新增设计'},
               'colors':{'value':desc,'source':'参考图'},'features':{'value':desc,'source':'参考图'},
               'reference_image':{'status':'AVAILABLE','path':assets[str(i)]['path']},
               'provisional_size':{'height_m':h,'provisional':provisional,'approved':not provisional,'source':'用户本轮确认沿用' if not provisional else '临时制作尺度'},
               'relative_scale':{'relative_to':'阿呜::普通儿童形态','ratio':h/1.4},
               'joints':{'value':'机械铰链、转轴与承重结构' if code in ('L','F','P','M','B','Y') else '参考图对应关节结构'},
               'weapons':{'value':'弓形武器与金色破空光波' if code=='M' else '磁电流与闪电' if code=='B' else '按剧本'},
               'damage':{'value':'按本集逐段状态变化，不自动修复'},
               'transform_lineage':{'value':'裂空迷你飞机/迷你人形/巨大飞机/人形机甲；阿呜普通/狮牙超人；游隼无人机/晶兽'},
               'required_tokens':tokens}
        display={'A':'普通儿童阿呜','H':'狮牙超人','L':'迷你人形裂空','F':'迷你飞机裂空','P':'巨大飞机裂空','M':'人形机甲裂空'}.get(code,ch)
        if display not in state['aliases']:state['aliases'].append(display)
        if code=='Q':state['aliases'].append('模糊声音')
        if code=='F':desc=desc.replace('橙翼','橙色机翼');state['identity']['value']=desc;state['features']['value']=desc
        states[sid]=state;specs[code]={'state_id':sid,'name':display,'description':desc,'height':h,'asset':i,'robot':code in ('L','F','P','M','B','Y')}
    save(EP/'config/states.json',{'_meta':{'scale_root':'阿呜::普通儿童形态','episode':'EP12','source':'用户已确认尺度，参考图身份及临时非主角尺度分开记录'},'states':states})
    save(EP/'config/specs.json',specs)
    voices={'阿呜':'普通话男童，明亮清脆中高音，快意而咬字清楚；狮牙超人维持同一声纹，戴面罩不做嘴部动画',
            '大彪':'普通话男童，偏低中音、鼻腔共鸣厚，逞强时抬下巴，慌张时气息短促',
            '小智':'普通话男童，偏高细亮音，咬字精细略带鼻音，算计时放轻而不加速',
            '裂空':'普通话年轻男性，清亮偏高、有锋芒，玩笑时轻佻、保护同伴时坚决；所有形态相同声纹，无嘴部动画',
            '老师':'普通话成年男性，中低温和音，课堂清楚有停顿，训诫时短促有力',
            '游隼晶兽':'普通话低沉金属共鸣音，愤怒的短句，电子尾音克制；喙形面甲固定不张开',
            '翼刃':'普通话低中音男性，冷静、轻气声、句尾有算计的停顿；面甲固定不张嘴',
            '模糊声音':'普通话年轻男性，沙哑而倔强，带轻微回声；画外音不绑定嘴部动画'}
    save(EP/'config/voice_profiles.json',{'status':'导演拟定声音描述，非已验证声纹锁定','robot_speech':'固定面甲，只有肢体动作和声音，不张嘴','voices':voices})
    print(json.dumps({'assets_prepared':len(assets),'states':len(states),'production_lines':len(out),'script':str(script)},ensure_ascii=False))


if __name__=='__main__': main()
