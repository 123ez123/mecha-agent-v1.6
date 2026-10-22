import json, shutil
from pathlib import Path
import pytest
from PIL import Image
import agent_core as a

@pytest.fixture
def project(tmp_path, monkeypatch):
 root=tmp_path/'agent';(root/'sources').mkdir(parents=True);(root/'skill').mkdir(parents=True)
 shutil.copyfile(a.WORLD, root/'sources'/'世界观设定.docx')
 shutil.copyfile(a.SKILL, root/'skill'/'SKILL.md')
 ep=root/'episodes'/'EP01'
 for attr,value in [('ROOT',root),('EP',ep),('CFG',ep/'config'),('RT',ep/'runtime'),('OUT',ep/'output'),('PROMPTS',ep/'output'/'prompts'),('VIDEOS',ep/'output'/'videos'),('WORLD',root/'sources'/'世界观设定.docx'),('SKILL',root/'skill'/'SKILL.md')]:monkeypatch.setattr(a,attr,value)
 a.ensure()
 (ep/'script'/'episode.txt').write_text('阿呜发现窗外有人呼救。\n狮心从书包里探头。\n阿呜决定去救人。',encoding='utf-8')
 p=ep/'assets'/'awu.png';Image.new('RGB',(32,32),(204,144,100)).save(p)
 p=ep/'assets'/'mini.png';Image.new('RGB',(32,32),(100,144,204)).save(p)
 p=ep/'assets'/'street.png';Image.new('RGB',(32,32),(150,160,170)).save(p)
 a.write_json(a.CFG/'state_locks.json',{
  '阿呜::日常态':{'height_cm':125,'reference_assets':['awu.png'],'approved':True,'head_body_ratio':4},
  '狮心::迷你玩具态':{'height_cm':25,'reference_assets':['mini.png'],'approved':True,'head_body_ratio':2.4}})
 a.write_json(a.CFG/'asset_registry.json',{})
 return ep

def make_plan():
 return {'signature':a.base_sig(),'story_analysis':{'summary':'阿呜救人','emotional_arc':[{'emotion':'关切'}],'estimated_total_seconds':15},'segments':[
  {'id':1,'start_unit':1,'end_unit':2,'seconds':8,'emotion':'紧张','dramatic_purpose':'引发救援动机','camera_intent':'空间介绍','character_forms':[{'character':'阿呜','form':'日常态'},{'character':'狮心','form':'迷你玩具态'}],'required_assets':['street.png'],'continuity_before':'两人面对窗外','continuity_after':'阿呜向门口迈步'},
  {'id':2,'start_unit':3,'end_unit':3,'seconds':7,'emotion':'坚定','dramatic_purpose':'建立少年队长决策','camera_intent':'主角特写','character_forms':[{'character':'阿呜','form':'日常态'}],'required_assets':['street.png'],'continuity_before':'阿呜向门口迈步','continuity_after':'走出房间'}]}

def make_prompt(seg,total,images):
 # 这是供 pytest 使用的具体镜头质量样本，不是成片原文提示词。
 sec=seg['seconds']
 chars='；'.join(f"{ch['character']}当前{ch['form']}高度{a.lock_data()[ch['character']+'::'+ch['form']]['height_cm']}cm，角色造型与体型固定" for ch in seg['character_forms'])
 refs='；'.join(f'{tag}：身份和当前形态参考，锁定轮廓、尺寸、服装与机甲结构' for tag in images)
 fields={
  '生成规格':f'片段 {seg["id"]:02d}/{total:02d}；1 个镜头；总时长 {sec} 秒；16:9。',
  '场景背景':'中国城市家庭卧室，晴天上午，阿呜听到窗外异常声音，决定赶去确认情况。空间只有一个房间，故事信息不依赖之前任何片段。',
  '当前参考素材':refs+'。'+chars+'。阿呜短黑发、浅蓝外套、运动鞋；机械角色当前外甲为红铜色、正面有金色核心。',
  '场地布局':'前景左侧摆放棕色木桌，中景阿呜位于画面左侧，窗户位于画面右侧后方，远景是城市住宅；镜头位于房间南侧，主光从窗户右后方进入，人物与道具关系保持清楚。',
  '首帧／场面调度':'第一帧阿呜站在画面左侧，身体面向右边窗户，左手扶住书桌，右手垂放；窗户外可以看见城市街区。阿呜听到异响后抬头并向窗户迈一步，房内物件清晰可见。',
  '镜头模式':f'单一连续镜头，只允许当前持续运动，不切镜。\n0.0s–{sec}.0s — 唯一连续镜头：阿呜看向窗户并做出决定。',
  '光学与景别':'单一中景MS，摄影机位于人物前左侧约25°，机位高度约1.25米，平视FOV 47°，阿呜占画面左半部分，右后方窗户为视线目标，面部保持焦点清晰。',
  '摄影机':f'摄影机起始位于阿呜前左侧约2.5米，镜头高度1.25米，画面左侧锁定阿呜上半身；0.0–{sec}.0秒相机固定机位、固定FOV，焦点从阿呜眼睛稳定落到窗户方向，结束时保留人物向右迈步的完整构图。',
  '动作':f'0.0秒阿呜先抬起视线，随后缓慢转头看向窗外的异常方向，脚步沿房间地面稳稳前移；{sec}.0秒时在窗边停住，形成清楚的动作结束状态。',
  '表演':'阿呜先困惑后好奇，眉头轻挑、头颈转向窗外，身体重心转移到右脚，停住后眼神变得坚定，整个表情变化自然清晰。',
  '物理效果':'地面与鞋底之间有稳定接触影，人物抬脚时服装自然滞后摆动；机械部件如有出镜，关节角度遵守明确受力方向。',
  '灯光':'右后方窗户的上午自然光作为主光源，左侧室内墙面提供柔和补光，人物脸部曝光稳定，房间桌椅保持一致的漫反射材质。',
  '声音':'听到窗外远处人群呼喊和城市背景声，阿呜短促吸气并轻声回应；本片段全程无 BGM、无配乐、无背景音乐；音轨仅由对白、环境声和动作音效组成。',
  '风格':'高端3D动画电影风格，精细PBR材质，真实环境接触和清晰的电影摄影动机，不增加未给定的无关奇观。',
  '输出设置':f'原生720p、16:9、总时长{sec}秒；最终剪辑时间线24fps，平台原生输出按实际设置，动作平稳。',
  '正向锁定':chars+'。固定住宅房间结构和右侧窗户，阿呜的浅蓝服装与人物体态不变；最后一帧阿呜站在房间中偏右位置看向窗户，面部处于明确焦点。'
 }
 return '\n'.join(k+'\n'+fields[k] for k in a.HEADINGS if k in fields)

def test_inspect_waiting_without_script(project):
 (project/'script'/'episode.txt').unlink()
 report=a.inspect()
 assert report['status']=='WAITING_FOR_EPISODE_SCRIPT'
 assert report['skill']['has_structure'] is True
 with pytest.raises(a.Blocked):a.export_plan_packet()

def test_gates_and_real_validation(project):
 plan=make_plan()
 assert a.save_plan(plan)['segments']==2
 with pytest.raises(a.Blocked):a.approve('assets')
 a.approve('plan');assert a.asset_audit()['ready'] is True
 a.approve('assets')
 with pytest.raises(a.Blocked):a.approve('prompts')
 for seg in plan['segments']:
  ref=a.prompt_packet(seg,plan)['reference_images']
  assert ref
  (a.PROMPTS/f"{seg['id']:03d}.txt").write_text(make_prompt(seg,len(plan['segments']),ref),encoding='utf-8')
 a.write_json(a.RT/'prompts.json',{'items':{str(s['id']):{'file':f"{s['id']:03d}.txt",'images':a.prompt_packet(s,plan)['reference_images']} for s in plan['segments']}})
 assert a.validate_prompts()==[]
 a.approve('prompts')
 with pytest.raises(a.Blocked):a.render_videos(execute=True,budget=10)
 a.approve('video')
 with pytest.raises(a.Blocked):a.render_videos(execute=False,budget=10)
 with pytest.raises(a.Blocked):a.render_videos(execute=True,budget=0)
 with pytest.raises(a.Blocked):a.render_videos(execute=True,budget=10)

def test_missing_state_blocks(project):
 a.save_plan(make_plan());a.approve('plan')
 locks=a.lock_data();locks['狮心::迷你玩具态']['approved']=False
 a.write_json(a.CFG/'state_locks.json',locks)
 audit=a.asset_audit();assert not audit['ready']
 assert any('狮心' in x['name'] for x in audit['missing'])
 with pytest.raises(a.Blocked):a.approve('assets')

def test_no_hard_break_or_wrong_duration(project):
 plan=make_plan();bad=make_prompt(plan['segments'][0],2,{'@image1':'mini.png'})
 assert not a.check_prompt(bad,plan['segments'][0],2,{'@image1':'mini.png'})
 wrong=bad.replace('总时长 8 秒','总时长 16 秒').replace(a.MUSIC_LOCK,'背景音乐很多')
 assert len(a.check_prompt(wrong,plan['segments'][0],2,{'@image1':'mini.png'}))>=2
 plan['segments'][0]['seconds']=16
 assert any('时长' in x for x in a.validate_plan(plan))

def test_script_change_invalidates_plan(project):
 plan=make_plan();a.save_plan(plan);a.approve('plan')
 (project/'script'/'episode.txt').write_text('新版本剧本完全改变',encoding='utf-8')
 with pytest.raises(a.Blocked):a.approve('assets')


def test_url_safety():
 assert a.safe_media_url('https://example.com/abc.mp4')
 assert not a.safe_media_url('http://example.com/file.mp4')
 assert not a.safe_media_url('https://127.0.0.1/video.mp4')

def test_web_control_home(project):
 from fastapi.testclient import TestClient
 from webapp import app
 with TestClient(app) as cli:
  resp=cli.get('/')
  assert resp.status_code==200
  assert '机甲动画单集自动制作' in resp.text
  assert '付费' in resp.text
  denied=cli.post('/act',data={'op':'approve-video'})
  assert denied.status_code==200
  assert '已拦截' in denied.text


def test_ffmpeg_actual_stitch(project):
 import subprocess
 if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):pytest.skip('ffmpeg not available')
 plan=make_plan();a.save_plan(plan)
 for s in plan['segments']:
  path=a.VIDEOS/f"{s['id']:03d}.mp4"
  cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i',
       f'color=c=blue:s=160x90:r=24:d=0.35','-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000',
       '-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(path)]
  r=subprocess.run(cmd,capture_output=True,text=True)
  assert r.returncode==0,r.stderr
 final=a.stitch()
 assert Path(final).exists() and a.check_video(Path(final))
 assert Path(final).stat().st_size>1000

def test_batch_executor_mock_transport_only(project,monkeypatch):
 # 这不是真实 API 连接测试；只验证并发调度与防止重复提交。
 plan=make_plan();a.save_plan(plan);a.approve('plan');a.approve('assets')
 for seg in plan['segments']:
  imgs=a.prompt_packet(seg,plan)['reference_images']
  (a.PROMPTS/f"{seg['id']:03d}.txt").write_text(make_prompt(seg,len(plan['segments']),imgs),encoding='utf-8')
 entries={str(s['id']):{'file':f"{s['id']:03d}.txt",'images':a.prompt_packet(s,plan)['reference_images']} for s in plan['segments']}
 a.write_json(a.RT/'prompts.json',{'items':entries})
 a.approve('prompts');a.approve('video')
 calls=[]
 monkeypatch.setattr(a,'runninghub_client',lambda:('https://www.runninghub.cn',{'Authorization':'Bearer FAKE'}))
 monkeypatch.setattr(a,'api_upload',lambda *args:'https://example.com/ref.png')
 def submit(cli,url,headers,data):
  assert '/sparkvideo-2.0-mini/multimodal-video' in url
  assert data['duration'] in ('8','7')
  assert data.get('imageUrls')
  calls.append(url)
  return {'taskId':f'mock-{len(calls)}'}
 monkeypatch.setattr(a,'api_post',submit)
 monkeypatch.setattr(a,'api_query',lambda cli,base,h,tid:{'status':'SUCCESS','results':[{'url':'https://example.com/a.mp4','outputType':'mp4'}]})
 def save_mock(cli,url,path):
  path.write_bytes(b'not a real mp4, intentionally mocked')
  monkeypatch.setattr(a,'check_video',lambda f:Path(f).exists())
 monkeypatch.setattr(a,'download_video',save_mock)
 result=a.render_videos(execute=True,budget=10,max_workers=2)
 assert len(calls)==2
 assert all(v['status']=='downloaded' for v in result.values())
 a.render_videos(execute=True,budget=10,max_workers=2)
 assert len(calls)==2 # 已下载镜头不重复付费提交
