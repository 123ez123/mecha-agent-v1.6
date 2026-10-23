"""运行器回归：导入校验、provenance、过期输入包、seed 伪造、分段语义、独立 QC 门槛、finalize 门禁。"""
import json, sys, copy
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mecha_tools import pipeline as P

SMOKE = ROOT / 'tests' / 'fixtures' / 'smoke_run'   # smoke run 的 imported/ 与 prompts_v4/ 只读副本（Agent 包不带 output/runs）
G = 'pytest'
# smoke prompts_v4/S004 CUT2 写“摄影机位于阿呜前右约30°…保持在轴线南侧”，而阿呜面朝西（妈妈方向），
# 前右=西北=轴线北侧：v1.2 空间 QC 查出的真实矛盾。回放时用修正样本（前右→前左），smoke run 本身不改。
# smoke prompts_v4/S003 阿呜“低声自语”12 字只给 3.5s（3.4 字/秒）：v1.3 起“慢/低声”类 ≤3 字/秒真正执行，
# 回放用修正样本（7.8–11.3 → 7.5–11.5 秒），smoke run 本身不改。
FIXED = {'prompts_v4/S004.txt': ROOT / 'tests' / 'fixtures' / 'smoke_v4_S004_fixed.txt',
         'prompts_v4/S003.txt': ROOT / 'tests' / 'fixtures' / 'smoke_v4_S003_fixed.txt'}


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'RUNS', tmp_path / 'runs')
    # Replay the historical v1.1 package with its original policy, not today's
    # default for newly authored episodes. v1.7 has separate activation tests.
    monkeypatch.setattr(P, 'DIRECTOR_POLICY', tmp_path / 'historical_no_director_policy.json')
    return tmp_path


def body(stage):
    d = json.loads((SMOKE / 'imported' / f'{stage}.json').read_text(encoding='utf-8'))
    return {k: v for k, v in d.items() if k not in ('stage', 'run_id', 'input_packet_sha256', 'generator')}


def write(run, stage, b, tmp, **gen):
    pk = P.export_packet(run, stage)
    doc = {'stage': stage, 'run_id': run, 'input_packet_sha256': pk['packet_sha256'],
           'generator': {'who': 'pytest 固定样本', 'mode': 'external_model_import', 'generated_at': 'x', 'seed': None, 'temperature': None, **gen}, **b}
    f = tmp / f'{stage}.json'; f.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
    return f, doc


def build_to(run, tmp, upto, strict=False):
    P.init_run(run, 'lines:6-17', spatial_strict=strict)   # smoke 样本写于 v1.2 之前：旧版空间模式
    order = ['01_script_analysis', '02_emotion_relations', '03_duration_estimate', '04_segmentation', '05_asset_states', '06_continuity', '07_prompts']
    for st in order[:order.index(upto) + 1]:
        b = body(st)
        if st == '07_prompts':
            for p in b['prompts']:
                pf = p.pop('prompt_file')
                p['prompt_text'] = FIXED.get(pf, SMOKE / pf).read_text(encoding='utf-8')
        f, _ = write(run, st, b, tmp)
        r = P.import_stage(run, st, str(f), G)
        assert r['ok'], (st, r)


def test_full_smoke_replay_passes_and_records_provenance(runs):
    build_to('t1', runs, '07_prompts')
    q = P.run_qc('t1')
    assert q['all_pass'] and q['segments_pass'] == 4
    prov = (P.run_dir('t1') / 'provenance.jsonl').read_text(encoding='utf-8')
    assert '"event": "import"' in prov and 'external_model_import' in prov
    with pytest.raises(P.PipelineError):
        P.finalize('t1')                         # 未做独立导演 QC 不得 FINAL
    assert P.finalize('t1', draft=True)['status'] == 'DRAFT_HARDQC_PASS_DIRECTORQC_PENDING'


def test_hash_mismatch_rejected(runs):
    P.init_run('t2', 'lines:6-17')
    f, doc = write('t2', '01_script_analysis', body('01_script_analysis'), runs)
    doc['input_packet_sha256'] = '0' * 64
    f.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
    r = P.import_stage('t2', '01', str(f), G)
    assert not r['ok'] and any('input_packet_sha256' in e for e in r['errors'])
    assert list((P.run_dir('t2') / 'rejected').glob('*.errors.json'))


def test_fake_seed_rejected(runs):
    P.init_run('t3', 'lines:6-17')
    f, _ = write('t3', '01_script_analysis', body('01_script_analysis'), runs, seed=42, temperature=0.7)
    r = P.import_stage('t3', '01', str(f), G)
    assert not r['ok'] and any('seed' in e for e in r['errors'])


def test_stale_upstream_rejected(runs):
    build_to('t4', runs, '04_segmentation')
    pk = P.export_packet('t4', '05_asset_states')
    b = body('04_segmentation'); b['segments'][0]['emotion'] = '改过'
    f, _ = write('t4', '04_segmentation', b, runs)
    assert P.import_stage('t4', '04', str(f), G)['ok']
    doc = {'stage': '05_asset_states', 'run_id': 't4', 'input_packet_sha256': pk['packet_sha256'],
           'generator': {'who': 'x', 'mode': 'external_model_import', 'generated_at': 'x'}, **body('05_asset_states')}
    f5 = runs / 'f5.json'; f5.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
    r = P.import_stage('t4', '05', str(f5), G)
    assert not r['ok'] and any('过期' in e for e in r['errors'])


@pytest.mark.parametrize('mut,needle', [
    (lambda s: s[0].update(seconds=16), 'maximum'),
    (lambda s: s[2].update(seconds=6), '须拆段'),
    (lambda s: s[2].update(dialogue_ids=['D004']), 'dialogue_ids 应为'),
    (lambda s: s[3].update(line_start=16), '覆盖不完整'),
    (lambda s: s[3].update(event_ids=[]), '关键事件未分配'),
    (lambda s: s[0].update(characters=['阿呜::不存在形态']), '不在本 run 状态库'),
])
def test_segmentation_semantic_errors(runs, mut, needle):
    build_to('t5', runs, '03_duration_estimate')
    b = copy.deepcopy(body('04_segmentation')); mut(b['segments'])
    f, _ = write('t5', '04_segmentation', b, runs)
    r = P.import_stage('t5', '04', str(f), G)
    assert not r['ok'] and any(needle in e for e in r['errors']), r['errors']


def test_continuity_mismatch_rejected(runs):
    build_to('t6', runs, '05_asset_states')
    b = copy.deepcopy(body('06_continuity'))
    b['segments'][1]['start_state']['阿呜::普通儿童形态']['position'] = '突然出现在门外'
    f, _ = write('t6', '06_continuity', b, runs)
    r = P.import_stage('t6', '06', str(f), G)
    assert not r['ok'] and any('末帧≠下一段首帧' in e for e in r['errors'])


def test_opted_in_continuity_import_rejects_omitted_person_and_null_state(runs):
    build_to('complete_states', runs, '05_asset_states')
    cfg = P.cfg_of('complete_states')
    cfg['director_policy'] = {'continuity_contract': {'require_actor_endpoints': True}}
    P.wj(P.run_dir('complete_states') / 'run.json', cfg)
    b = copy.deepcopy(body('06_continuity'))
    # Remove a planned person everywhere, so an adjacent equality check cannot
    # accidentally catch the omission on behalf of the new completeness gate.
    for segment in b['segments']:
        for side in ('start_state', 'end_state'):
            segment[side].pop('妈妈::日常形态', None)
    f, _ = write('complete_states', '06_continuity', b, runs)
    result = P.import_stage('complete_states', '06', str(f), G)
    assert not result['ok'] and any('妈妈' in e and '缺少' in e for e in result['errors'])
    b = copy.deepcopy(body('06_continuity'))
    b['segments'][0]['start_state']['阿呜::普通儿童形态']['position'] = None
    f, _ = write('complete_states', '06_continuity', b, runs)
    result = P.import_stage('complete_states', '06', str(f), G)
    assert not result['ok'] and any('schema:' in e and 'position' in e for e in result['errors'])


def _qc_doc(total=92, verdict='PASS', indep=True, spatial=True):
    dims = ['独立完整性', '剧情原意', '摄影机', '表演情绪', '人物机甲比例一致性', '动作物理', '对白时间匹配', '连续性', 'Skill结构遵守', 'Seedance可执行性']
    sc = {d: total / 10 for d in dims}
    segs = [{'segment_id': i, 'scores': sc, 'total': total, 'verdict': verdict, 'issues': []} for i in range(1, 5)]
    d = {'reviewer_independent_of_generator': indep, 'segments': segs, 'average': total}
    if spatial:   # 旧版样本无空间声明 → 硬 QC 要求导演逐段人工核对空间
        d['spatial_manual_review'] = [{'segment_id': i, 'confirmed': True, 'note': '按俯视图核对机位、朝向、画面左右与比例，无矛盾'} for i in range(1, 5)]
    return d


QCW = 'pytest 独立QC样本'


@pytest.mark.parametrize('kw,who,ok', [({}, QCW, True), (dict(total=84, verdict='PASS'), QCW, False), (dict(indep=False), QCW, False),
                                       ({}, 'pytest 固定样本', False)])   # 最后一例：QC 身份与 07 生成者相同 → 拒收
def test_director_qc_import_rules(runs, kw, who, ok):
    build_to('t7', runs, '07_prompts')
    f, _ = write('t7', '08_director_qc', _qc_doc(**kw), runs, who=who)
    r = P.import_stage('t7', '08', str(f), G)
    assert r['ok'] is ok, r


def test_final_requires_director_qc_average(runs):
    build_to('t8', runs, '07_prompts'); P.run_qc('t8')
    f, _ = write('t8', '08_director_qc', _qc_doc(total=88), runs, who=QCW)   # 每段≥85 但均分<90
    assert P.import_stage('t8', '08', str(f), G)['ok']
    with pytest.raises(P.PipelineError):
        P.finalize('t8')
    f, _ = write('t8', '08_director_qc', _qc_doc(total=93), runs, who=QCW)
    assert P.import_stage('t8', '08', str(f), G)['ok']
    assert P.finalize('t8')['status'] == 'FINAL'


def test_changed_prompt_cannot_reuse_old_reviews(runs):
    build_to('stale_review', runs, '07_prompts'); P.run_qc('stale_review')
    f, _ = write('stale_review', '08_director_qc', _qc_doc(total=93), runs, who=QCW)
    assert P.import_stage('stale_review', '08', str(f), G)['ok']
    assert P.finalize('stale_review')['status'] == 'FINAL'
    pr = P.imported('stale_review', '07_prompts')
    pr['prompts'][0]['prompt_text'] += '\n文本已返修。'
    P.wj(P.run_dir('stale_review') / 'imported/07_prompts.json', pr)
    with pytest.raises(P.PipelineError, match='过期|变化|重新'):
        P.finalize('stale_review')


def test_reviewer_packet_rejects_prompt_file_changed_after_export(runs):
    build_to('stale_packet', runs, '07_prompts')
    f, _ = write('stale_packet', '08_director_qc', _qc_doc(total=93), runs, who=QCW)
    pr = P.imported('stale_packet', '07_prompts')
    text = pr['prompts'][0].pop('prompt_text')
    pr['prompts'][0]['prompt_file'] = 'changed.txt'
    P.wj(P.run_dir('stale_packet') / 'imported/07_prompts.json', pr)
    (P.run_dir('stale_packet') / 'changed.txt').write_text(text, encoding='utf-8')
    # Re-export against the file reference, then modify only that file.
    f, _ = write('stale_packet', '08_director_qc', _qc_doc(total=93), runs, who=QCW)
    (P.run_dir('stale_packet') / 'changed.txt').write_text(text + '\n返修。', encoding='utf-8')
    result = P.import_stage('stale_packet', '08', str(f), G)
    assert not result['ok']


def test_director_review_cannot_omit_segments(runs):
    build_to('missing_review', runs, '07_prompts')
    doc = _qc_doc(total=93)
    doc['segments'] = doc['segments'][:1]
    f, _ = write('missing_review', '08_director_qc', doc, runs, who=QCW)
    assert not P.import_stage('missing_review', '08', str(f), G)['ok']


def test_final_requires_spatial_manual_review(runs):
    build_to('t9', runs, '07_prompts'); q = P.run_qc('t9')
    assert q['all_pass'] and sorted(q['spatial_manual_review']) == [1, 2, 3, 4]
    f, _ = write('t9', '08_director_qc', _qc_doc(total=93, spatial=False), runs, who=QCW)
    assert P.import_stage('t9', '08', str(f), G)['ok']
    with pytest.raises(P.PipelineError):
        P.finalize('t9')                         # 空间人工核对缺失 → 不得 FINAL
    assert P.finalize('t9', draft=True)['status'] != 'FINAL'
    doc = _qc_doc(total=93); doc['spatial_manual_review'][2]['confirmed'] = False
    f, _ = write('t9', '08_director_qc', doc, runs, who=QCW)
    assert P.import_stage('t9', '08', str(f), G)['ok']
    with pytest.raises(P.PipelineError):
        P.finalize('t9')                         # 有一段未确认 → 不得 FINAL
    f, _ = write('t9', '08_director_qc', _qc_doc(total=93), runs, who=QCW)
    assert P.import_stage('t9', '08', str(f), G)['ok']
    assert P.finalize('t9')['status'] == 'FINAL'


def test_strict_run_blocks_undeclared_prompts(runs):
    build_to('t10', runs, '07_prompts', strict=True)
    assert P.cfg_of('t10')['spatial_strict'] is True and P.cfg_of('t10')['spatial_rules'] == 'v1.4'
    q = P.run_qc('t10')
    assert not q['all_pass']
    rep = json.loads((P.run_dir('t10') / 'qc' / 'HARD_QC_REPORT.json').read_text(encoding='utf-8'))
    assert any('[空间声明]' in e for s in rep['per_segment'].values() for e in s['errors'])


def test_smoke_original_s004_flagged(runs):
    """smoke 原文 S004 的真实方位矛盾必须被查出（旧版模式也报错）。"""
    from mecha_tools.spatial_qc import check_spatial
    S = json.loads((ROOT / 'output' / 'baseline' / 'CHARACTER_STATES.json').read_text(encoding='utf-8'))
    ctx = {'states': S, 'characters': ['阿呜::普通儿童形态', '妈妈::日常形态', '炎狮::迷你人形机甲'], 'spatial_strict': False}
    bad = (SMOKE / 'prompts_v4' / 'S004.txt').read_text(encoding='utf-8')
    assert any('[罗盘矛盾] CUT 2' in e for e in check_spatial(bad, ctx)['errors'])
    assert not check_spatial(FIXED['prompts_v4/S004.txt'].read_text(encoding='utf-8'), ctx)['errors']


def test_run_isolation(runs):
    P.init_run('A', 'full'); P.init_run('B', 'scene:1')
    assert P.cfg_of('A')['scope'] != P.cfg_of('B')['scope']
    with pytest.raises(P.PipelineError):
        P.init_run('A', 'full')
