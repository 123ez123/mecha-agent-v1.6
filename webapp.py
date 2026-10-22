"""本地中文生产控制台；只有本机访问，不暴露密钥。"""
import html, json
from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, RedirectResponse
import agent_core as a

app=FastAPI(title='机甲动画单集 Agent')
CSS='''<style>body{background:#f5f7fa;color:#243044;font-family:system-ui,-apple-system,"Microsoft Yahei",sans-serif;max-width:1080px;margin:36px auto;padding:0 18px;line-height:1.7}h1{font-size:26px}h2{font-size:18px;margin:25px 0 10px}section{background:white;border:1px solid #dde4ee;border-radius:15px;padding:20px;margin:16px 0}button{border:0;background:#1b4f82;color:white;padding:10px 17px;border-radius:8px;cursor:pointer}button.danger{background:#b04138}input,textarea{border:1px solid #ccd4dd;border-radius:7px;padding:9px;font:inherit;max-width:100%}textarea{width:98%;min-height:175px;font:12px monospace}code{background:#edf2f7;padding:2px 4px;border-radius:4px}small{color:#596b7e}pre{white-space:pre-wrap;word-break:break-word;background:#f7f9fc;border-radius:8px;padding:14px;max-height:380px;overflow:auto}form{display:inline-block;margin:4px 8px 4px 0}.bad{color:#9a301d}.good{color:#14713e}</style>'''
def esc(x):return html.escape(str(x))
def read_block(label, content):return f'<details><summary>{esc(label)}</summary><pre>{esc(json.dumps(content,ensure_ascii=False,indent=2))}</pre></details>'
@app.get('/',response_class=HTMLResponse)
def home():
 insp=a.inspect();ap=a.read_json(a.RT/'approvals.json');plan=a.read_json(a.RT/'plan.json');asset=a.read_json(a.RT/'asset_audit.json');prompt=a.read_json(a.RT/'prompts.json');jobs=a.read_json(a.RT/'jobs.json')
 status=f"剧本：{'已上传' if insp['script']['exists'] else '待上传'} · 分段：{len(plan.get('segments',[]))} · 资产检查：{'通过' if asset.get('ready') else '待通过'} · 提示词：{len(prompt.get('items',{}))} · 视频：{len(list(a.VIDEOS.glob('*.mp4')))}"
 out='<!doctype html><html lang="zh"><meta charset="utf-8"><title>机甲单集 Agent</title>'+CSS+'<body><h1>机甲动画单集自动制作 Agent · V1</h1><p>'+esc(status)+'</p>'
 out+='<section><h2>① 剧本与世界观</h2><p>世界观和原版 Skill 已导入。将单集剧本放入 <code>episodes/EP01/script/</code>，角色/场景图放入 <code>episodes/EP01/assets/</code>。</p><form action="/act" method="post"><input type="hidden" name="op" value="inspect"><button>重新扫描资产</button></form><form action="/act" method="post"><input type="hidden" name="op" value="analyze"><button>调用已配置 LLM 分析剧本并拆分</button></form>'+read_block('当前文件扫描',insp)+'</section>'
 out+='<section><h2>② 剧本分析与 15 秒分段审核</h2>'+read_block('故事分析、情绪与完整分段方案',plan)
 out+='<form action="/act" method="post"><input type="hidden" name="op" value="approve-plan"><button>我确认当前分段计划</button></form></section>'
 out+='<section><h2>③ 多形态比例锁定与资产审核</h2><p>使用 <code>config/state_locks.json</code> 锁定每个角色的每种形态、尺寸与参考图。缺少实际尺寸或形态参考图时不能放行。</p>'+read_block('资产报告',asset)
 out+='<form action="/act" method="post"><input type="hidden" name="op" value="audit"><button>检查比例和资产</button></form><form action="/act" method="post"><input type="hidden" name="op" value="approve-assets"><button>我确认资产和比例</button></form></section>'
 out+='<section><h2>④ 批量生成与审核 Skill 提示词</h2><p>严格按你原版 Skill 的所有固定区块输出；对所有镜头执行格式与引用检查。</p><form action="/act" method="post"><input type="hidden" name="op" value="prompts"><button>批量生成全部提示词</button></form><form action="/act" method="post"><input type="hidden" name="op" value="sync-prompts"><button>校验 Codex/ChatGPT 写入的提示词文件</button></form><form action="/act" method="post"><input type="hidden" name="op" value="approve-prompts"><button>我确认提示词</button></form>'+read_block('提示词检查',prompt)+'</section>'
 out+='<section><h2>⑤ 付费 RunningHub 提交（必须再次确认）</h2><p class="bad">本动作真实扣费。审核后还必须输入预算并点击执行。视频会异步保存至 output/videos。</p><form action="/act" method="post"><input type="hidden" name="op" value="approve-video"><button class="danger">我授权进入本轮付费生成</button></form><form action="/act" method="post"><input type="hidden" name="op" value="video"><label>人民币预算上限 <input name="budget" type="number" step="0.01" min="0" required></label><label>最大并发 <input name="workers" type="number" value="3" min="1" max="20"></label><button class="danger">执行本轮付费视频生成</button></form>'+read_block('生成任务与错误',jobs)+'</section>'
 out+='<section><h2>⑥ 完整视频拼接</h2><p>所有片段必须是真实有效 MP4；自动转为 720p/24fps 并拼接。</p><form action="/act" method="post"><input type="hidden" name="op" value="stitch"><button>拼接真实完整初稿</button></form></section>'
 out+='<p><small>本机控制台 127.0.0.1:8790，仅展示真实文件/状态；无密钥时不会声称视频已生成。API 费用以 RunningHub 实际账单为准。</small></p></body></html>'
 return out

@app.post('/act',response_class=HTMLResponse)
def act(op:str=Form(...),budget:float=Form(0),workers:int=Form(3)):
 try:
  if op=='inspect':result=a.inspect()
  elif op=='analyze':result=a.analyze_with_llm()
  elif op=='audit':result=a.asset_audit()
  elif op=='approve-plan':result=a.approve('plan')
  elif op=='approve-assets':result=a.approve('assets')
  elif op=='prompts':result=a.generate_prompts()
  elif op=='sync-prompts':
   from cli import main
   # 复用提示词验证而不是触发不存在的 UI 操作
   plan=a.read_json(a.RT/'plan.json');items={};failed={}
   for seg in plan.get('segments',[]):
    path=a.PROMPTS/f"{seg['id']:03d}.txt"
    if path.exists():
     refs=a.prompt_packet(seg,plan)['reference_images'];errors=a.check_prompt(path.read_text(encoding='utf-8'),seg,len(plan['segments']),refs)
     if errors:failed[str(seg['id'])]=errors
     else:items[str(seg['id'])]={'file':path.name,'images':refs}
    else:failed[str(seg['id'])]=['缺少文件']
   result={'items':items,'failures':failed};a.write_json(a.RT/'prompts.json',result)
  elif op=='approve-prompts':result=a.approve('prompts')
  elif op=='approve-video':result=a.approve('video')
  elif op=='video':result=a.render_videos(execute=True,budget=budget,max_workers=workers)
  elif op=='stitch':result=a.stitch()
  else:raise a.Blocked('未知操作')
  message='操作完成；结果：'+json.dumps(result,ensure_ascii=False)[:1500]
  col='good'
 except Exception as err:
  message='已拦截或失败：'+str(err);col='bad'
 return '<html lang="zh"><meta charset="utf-8">'+CSS+'<body><section><p class="'+col+'">'+esc(message)+'</p><a href="/">返回控制台</a></section></body></html>'
