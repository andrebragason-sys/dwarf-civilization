"""Bounded drink-stock trends. Net stock change is not measured consumption."""


def update_trend(memory, snapshot, observation):
    """Persist at most eight samples; never grant permission to advance time."""
    values={k:snapshot.get(k) for k in ('year','tick','citizens')}
    values['drink']=observation.get('drink')
    if any(type(v) is not int or v<0 for v in values.values()):
        memory.clear()
        return {'status':'unknown','reason':'Missing game-time, population or reachable-stock evidence'}
    identity=[snapshot.get('save'),snapshot.get('site')]
    samples=memory.setdefault('samples',[])
    reset=(memory.get('fortress')!=identity or (samples and (
        values['year']!=samples[-1]['year'] or values['tick']<samples[-1]['tick']
        or values['citizens']!=samples[-1]['citizens'])))
    if reset:samples=[]
    memory['fortress']=identity
    # Repeated observations while paused are one sample, not evidence of a
    # sustainable supply. Replace it so manual changes do not leave stale stock.
    if samples and samples[-1]['tick']==values['tick']:
        samples[-1]=values
    else:samples.append(values)
    memory['samples']=samples[-8:]
    samples=memory['samples']
    result={'status':'collecting','sample_count':len(samples),'priority_recovery':False,
            'caveat':'Net reachable-stock change includes production, consumption, hauling and access changes; not a consumption rate or survival guarantee.'}
    if len(samples)<3:return result
    elapsed=samples[-1]['tick']-samples[0]['tick']
    change=samples[-1]['drink']-samples[0]['drink']
    floor=max(2,values['citizens']*2)
    result.update(observed_ticks=elapsed,net_drink_change=change,minimum_drink_reserve=floor)
    if change>=0:
        result['status']='no_net_decline'
        return result
    remaining=max(0,values['drink']-floor)*elapsed/(-change)
    result.update(status='declining',estimated_ticks_to_floor=round(remaining,2),
                  priority_recovery=remaining<=2*elapsed)
    return result
