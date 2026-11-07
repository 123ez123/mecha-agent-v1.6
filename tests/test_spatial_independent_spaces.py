"""EP14: a cockpit insert must not invent an axis with exterior opponents."""
from mecha_tools.spatial_qc import check_spatial


STATES = {'states': {n: {'character': n, 'aliases': []} for n in ('甲', '乙', '丙')}}
CONT = {'start_state': {
    '甲': {'position': '公园：东向x=-2m'},
    '乙': {'position': '公园：东向x=2m'},
    '丙': {'position': '驾驶舱：东向x=0m'},
}}


def check(cuts):
    lens = '\n'.join(f'CUT {i}：FOV 60°，镜头高度1m，平视。\n{t}'
                     for i, t in enumerate(cuts, 1))
    blocks = {'场地布局': '空间坐标：甲：原点西2m，面朝东；乙：原点东2m，面朝西；丙：原点位置，面朝北。\n场地边界：开阔。',
              '摄影机': '', '光学与景别': lens, '首帧／场面调度': ''}
    return check_spatial('', {'states': STATES, 'legacy_world': False, 'spatial_strict': True,
                             'continuity': CONT}, blocks=blocks, n_cuts=len(cuts))


PARK = '本镜独立空间：公园。\n本镜人物：甲：原点西2m，面朝东；乙：原点东2m，面朝西。\n'
CABIN = '本镜独立空间：驾驶舱。\n本镜人物：丙：原点位置，面朝北。\n'


def test_cockpit_insert_has_no_exterior_axis():
    r = check([PARK + '机位坐标：原点南4m，高1m，镜头朝北。',
               CABIN + '机位坐标：原点北4m，高1m，镜头朝南。'])
    assert not any('越轴' in e for e in r['errors']), r['errors']


def test_real_axis_error_survives_cockpit_insert():
    r = check([PARK + '机位坐标：原点南4m，高1m，镜头朝北。',
               CABIN + '机位坐标：原点北4m，高1m，镜头朝南。',
               PARK + '机位坐标：原点北4m，高1m，镜头朝南。'])
    assert any('越轴' in e for e in r['errors']), r['errors']


def test_scope_cannot_hide_other_park_actor():
    r = check(['本镜独立空间：公园。\n本镜人物：甲：原点西2m，面朝东。\n'
               '机位坐标：原点南4m，高1m，镜头朝北。'])
    assert any('空间成员' in e and '乙' in e for e in r['errors']), r['errors']


def test_unregistered_space_cannot_bypass_geometry():
    r = check([PARK.replace('公园', '临时随便命名') + '机位坐标：原点南4m，高1m，镜头朝北。'])
    assert any('空间成员' in e for e in r['errors']), r['errors']


def test_continuous_camera_move_carries_its_endpoint_into_next_cut():
    r = check([PARK + '机位坐标：原点南4m，高1m，镜头朝北。\n'
               '摄影机连续环绕180度，人物保持脚点。终点机位：原点北4m，高1m，镜头朝南。',
               PARK + '机位坐标：原点北4m，高1m，镜头朝南。'])
    assert not any('越轴' in e for e in r['errors']), r['errors']


def test_visible_walk_uses_end_positions_for_next_cut_axis():
    initial = PARK.replace('原点西2m', '原点西2m北2m').replace('原点东2m', '原点东2m北2m')
    r = check([initial + '机位坐标：原点西5m，高1m，镜头朝东。\n'
               '乙连续向北走。终点人物：甲：原点西2m北2m，面朝东；乙：原点东2m北8m，面朝西。',
               initial.replace('乙：原点东2m北2m', '乙：原点东2m北8m') +
               '机位坐标：原点西5m，高1m，镜头朝东。'])
    assert not any('越轴' in e for e in r['errors']), r['errors']
