"""Validate non-physical identities using imported directed transformations.

An ordinary off-screen actor is never exempt. Missing fusion components need
the fused body; a future fused body needs every source component, and vice versa.
"""
import re


def temporal_absences(ct, prefix, ctx, names, actual, err, cut, manual):
    declarations=[]
    for suffix in ('未形成形态', '已合并或解除形态'):
        m=re.search(re.escape(prefix+suffix)+r'\s*[：:]\s*([^。\n]+)',ct)
        declarations.append(m)
    if not any(declarations):
        return set(),False
    states=(ctx.get('states') or {}).get('states',{})
    incoming,outgoing={},{}
    for edge in ctx.get('transitions') or ctx.get('continuity',{}).get('transitions',[]):
        source=states.get(edge.get('from'),{}).get('character')
        target=states.get(edge.get('to'),{}).get('character')
        if source and target and source!=target:
            incoming.setdefault(target,set()).add(source)
            outgoing.setdefault(source,set()).add(target)
    future,gone=({n for _,_,n in names.find(m.group(1))} if m else set() for m in declarations)
    valid=set()
    for label,group,graph in [('未形成',future,incoming),('已合并或解除',gone,outgoing)]:
        for who in group:
            dependencies=graph.get(who,set())
            if who in actual or who in future&gone or not dependencies or not dependencies<=actual:
                err('变形时相',cut,f'{prefix}{label}声明 {who} 不受06有向变形及当前实体支持；所需实体{sorted(dependencies)}，当前实体{sorted(actual)}')
            else:valid.add(who)
    if future or gone:
        manual.append(f'CUT {cut} {prefix}按06有向变形区分实体与未形成/已合并身份；导演须核动作时点及唯一实体，不能仅凭名字关联放行')
    return valid,True
