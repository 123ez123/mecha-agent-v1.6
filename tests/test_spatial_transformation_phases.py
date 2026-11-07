"""Temporal identities must not be simultaneous bodies, or hide bystanders."""
from mecha_tools.spatial_qc import check_spatial


def check(edges, start, end, before, after, future='', gone='', end_future='', end_gone='', claim=''):
    names=set(start+end)
    states={'states':{x:{'character':x,'aliases':[]} for x in names}}
    pos=lambda xs:'；'.join(f'{x}：原点东{i*3}m，面朝北' for i,x in enumerate(xs))
    cont={'start_state':{x:{'position':'广场：东向x=0m'} for x in start},
          'end_state':{x:{'position':'广场：东向x=0m'} for x in end},
          'transitions':[{'from':a,'to':b} for a,b in edges]}
    lens='本镜独立空间：广场。\n本镜人物：'+pos(before)+'。\n'
    lens+=f'本镜未形成形态：{future or "无"}。\n本镜已合并或解除形态：{gone or "无"}。\n'
    lens+='机位坐标：原点南100m，高10m，镜头朝北。FOV 60°，平视。\n'
    cam='终点人物：'+pos(after)+'。\n'
    cam+=f'终点未形成形态：{end_future or "无"}。\n终点已合并或解除形态：{end_gone or "无"}。\n'
    cam+='终点机位：原点南100m，高10m，镜头朝北。'+claim
    blocks={'场地布局':'空间坐标：'+pos(sorted(names))+'。\n场地边界：室外开阔。',
            '光学与景别':lens,'摄影机':cam,'首帧／场面调度':''}
    return check_spatial('',{'states':states,'characters':list(names),'continuity':cont,
                            'transitions':cont['transitions'],'spatial_strict':True,'legacy_world':False},blocks=blocks,n_cuts=1)


def membership_errors(r):
    return [e for e in r['errors'] if '空间成员' in e or '变形时相' in e]


def test_valid_transformation_replaces_source_at_end():
    r=check([('甲','乙')],['甲'],['乙'],['甲'],['乙'],future='乙',end_gone='甲')
    assert not membership_errors(r),r['errors']


def test_valid_many_to_one_fusion():
    r=check([('甲','合体'),('乙','合体')],['甲','乙'],['合体'],['甲','乙'],['合体'],future='合体',end_gone='甲、乙')
    assert not membership_errors(r),r['errors']


def test_valid_disassembly_requires_all_parts():
    r=check([('合体','甲'),('合体','乙')],['合体'],['甲','乙'],['合体'],['甲','乙'],future='甲、乙',end_gone='合体')
    assert not membership_errors(r),r['errors']


def test_no_transition_cannot_hide_actor():
    r=check([],['甲','乙'],['甲','乙'],['甲'],['甲'],future='乙',end_future='乙')
    assert membership_errors(r)


def test_reverse_transition_cannot_authorize_future_target():
    r=check([('乙','甲')],['甲'],['乙'],['甲'],['乙'],future='乙',end_gone='甲')
    assert membership_errors(r)


def test_bystander_must_remain_tracked_at_both_endpoints():
    r=check([('甲','乙')],['甲','丙'],['乙','丙'],['甲','丙'],['乙'],future='乙',end_gone='甲')
    assert membership_errors(r)


def test_transition_does_not_allow_all_bodies_to_disappear():
    r=check([('甲','乙')],['甲'],['乙'],[],[],future='乙',gone='甲',end_future='乙',end_gone='甲')
    assert membership_errors(r)


def test_removed_source_cannot_have_an_end_position_claim():
    r=check([('甲','乙')],['甲'],['乙'],['甲'],['乙'],future='乙',end_gone='甲',claim='结束时甲在画面左。')
    assert any('变形时相' in e for e in r['errors'])


def test_removed_source_cannot_have_an_end_facing_claim():
    r=check([('甲','乙')],['甲'],['乙'],['甲'],['乙'],future='乙',end_gone='甲',claim='结束时甲面朝画面左。')
    assert any('变形时相' in e for e in r['errors'])
