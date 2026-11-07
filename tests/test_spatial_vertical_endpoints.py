"""Moving support surfaces and camera heights must use the current cut."""
from mecha_tools.spatial_qc import check_spatial

STATES={'states':{'甲':{'character':'甲','aliases':[],
                      'provisional_size':{'height_m':4}}}}

def result(lens,decl='甲：原点位置，面朝北，离地0m'):
    blocks={'场地布局':'空间坐标：'+decl+'。\n场地边界：开阔。',
            '光学与景别':lens,'摄影机':'','首帧／场面调度':''}
    return check_spatial('',{'states':STATES,'characters':['甲'],'legacy_world':False,
                             'spatial_strict':True},blocks=blocks,n_cuts=1)

def test_camera_below_new_support_height_is_not_inside_actor():
    r=result('WS全景，FOV 60°，平视。\n本镜人物：甲：原点位置，面朝北，离地10m。\n'
             '机位坐标：原点位置，高2m，镜头朝北。')
    assert not any('机位入体' in e for e in r['errors']),r['errors']

def test_camera_inside_new_support_height_is_rejected():
    r=result('WS全景，FOV 60°，平视。\n本镜人物：甲：原点位置，面朝北，离地10m。\n'
             '机位坐标：原点位置，高12m，镜头朝北。')
    assert any('机位入体' in e for e in r['errors']),r['errors']

def test_end_frame_uses_end_camera_height():
    r=result('WS全景，FOV 60°，平视。\n机位坐标：原点南10m，高2m，镜头朝北。\n'
             '摄影机上升10m。终点机位：原点南10m，高12m，镜头朝北。\n'
             '结束构图甲全身在画面中央。',decl='甲：原点位置，面朝北，离地10m')
    assert not any('上下视野' in e for e in r['errors']),r['errors']

def test_wrong_end_camera_height_still_fails():
    r=result('WS全景，FOV 60°，平视。\n机位坐标：原点南10m，高2m，镜头朝北。\n'
             '终点机位：原点南10m，高2m，镜头朝北。\n结束构图甲全身在画面中央。',
             decl='甲：原点位置，面朝北，离地10m')
    assert any('上下视野' in e for e in r['errors']),r['errors']
