"""Rebuild the fictional training ledger from two independent session packets."""
from pathlib import Path
from copy import deepcopy
from pke.store import digest,encode,seal
from pke.session import apply
from pke.engine import recalculate

def build():
    settings = [(1,True,"Аксиома или предельная оценка","#174d45"),(.9,False,"Высокодостоверная","#257466"),(.8,True,"Сильная","#308879"),(.6,True,"Обоснованная","#49998a"),(.5,False,"Слабая","#638d87"),(.5,True,"Нейтральная","#77818e"),(.4,True,"Скорее неверная","#aa855e"),(.2,True,"Маловероятная","#b46d50"),(0,False,"Крайне маловероятная","#ab524d"),(0,True,"Исключённая","#7f3b4e")]
    db = dict(metadata=dict(schema_version=1,version=0,title="Станция «Маяк»"),settings={"scale":[dict(min=m,inclusive=i,label=l,color=c) for m,i,l,c in settings]},models=["паспорт","инспекция"],event_spaces=["смена"],sources=[],evidence=[],nodes=[],relations=[],contradictions=[],sessions=[],history=[],recalculation_history=[])
    time = "2026-01-01T10:00:00Z"
    registry = {}
    def packet(s,task,result):
        return dict(base=digest(db),session=dict(id=s,task=task,started=time,ended=time,result=result,questions=["Как уточнить режим резервирования?"]),sources=[],evidence=[],nodes=[],relations=[])
    p = packet("S1","Зафиксировать учебные источники","Выделены цитаты и события одной смены")
    def node(k,title,parents,prob=.5,typ="hypothesis",method="expert",model="паспорт",ev=None):
        refs = sorted({s for a in parents for s in registry[a]["source_refs"]}) if parents else [k]
        evidence = ev or sorted({e for a in parents for e in registry[a]["evidence_ids"]})
        n = dict(id=k,name=k,type=typ,generation=1+max((registry[a]["generation"] for a in parents),default=-1),parents=parents,statement=title,context="Одна смена вымышленной станции",source_refs=refs,evidence_ids=evidence,probability=prob,ai_probability=prob,probability_method=method,space="смена",model=model,derivation="Учебная модель. "+title,arguments_for=["Основания: "+", ".join(evidence)],arguments_against=["Применимость ограничена указанным режимом."],assumptions=["Выбрана одна смена в рамках модели "+model],status="active",revision=1,session_id=p["session"]["id"],created_at=time)
        registry[k]=n
        p["nodes"].append(n)
    texts = {"A":["Паспорт считает резерв включённым.","Доля смен с готовым передатчиком равна 0,9.","Готовность передатчика и приёмника независимы в паспортной модели."],"B":["Доля смен с готовым приёмником равна 0,9.","При готовом передатчике вероятность квитанции равна 0,8."],"C":["Инспекция считает резерв выключенным.","В учебном режиме предусмотрены два взаимоисключающих сигнала: зелёный и красный."]}
    for k,lines in texts.items():
        path = f"sources/{k}.txt"
        raw = "Учебный вымышленный источник "+k+".\n"+"\n".join(lines)+"\n"
        Path(path).write_text(raw)
        p["sources"].append(dict(id=k,path=path,text=raw))
        ids=[]
        for j,line in enumerate(lines,1):
            e=f"{k}:{j}"
            ids.append(e)
            p["evidence"].append(dict(id=e,source=k,quote=line))
        node(k,"Учебный документ "+k,[],1,"source","axiom",ev=ids)
        for j,line in enumerate(lines,1):
            node(f"{k}.{j}",line,[k],1,"axiom","axiom",ev=[ids[j-1]],model="инспекция" if k=="C" else "паспорт")
    node("TX","Передатчик готов",["A.2"],.9,method="source")
    node("RX","Приёмник готов",["B.1"],.9,method="source")
    node("ACK","Квитанция при готовом передатчике",["B.2"],.8,method="source")
    db=apply(db,p,"user")
    p=packet("S2","Построить модель доступности","Сопоставлены паспортный и инспекционный режимы")
    def rel(k,args,target,op,kind="depends_on",weight=None):
        n=registry[target]
        evidence = ["A:3"] if kind=="independent" else n["evidence_ids"]
        r=dict(id=k,inputs=args,target=target,op=op,kind=kind,assumption="Независимость установлена паспортом A:3" if kind=="independent" else n["statement"],evidence_ids=evidence,model=n["model"],space="смена",version=1)
        if weight is not None:r["weight"]=weight
        p["relations"].append(r)
    def derived(k,title,args,op,kind="depends_on",parents=None,prior=.5):
        node(k,title,parents or args,prior,"synthesis" if len(args)>1 else "deduction")
        rel("r-"+k,args,k,op,kind)
    derived("BOTH","Оба устройства готовы",["TX","RX"],"and_ind","independent")
    derived("ANY","Готово хотя бы одно устройство",["TX","RX"],"or_ind","independent")
    derived("FAIL","Отказ хотя бы одного устройства",["BOTH"],"not",parents=["C.1"],prior=.9)
    derived("NONE","Оба устройства недоступны",["ANY"],"not")
    derived("ONE","Готово ровно одно устройство",["TX","RX","BOTH"],"xor")
    derived("TX_ONLY","Готов только передатчик",["TX","BOTH"],"difference")
    derived("ACK_TX","Передатчик готов и квитанция получена",["TX","ACK"],"and_cond")
    derived("VERIFY","Частота квитанций среди готовых передатчиков",["ACK_TX","TX"],"conditional")
    derived("BOUND","Границы совместной готовности по одним маргинальным оценкам",["TX","RX"],"and_bounds")
    node("GREEN","Появится зелёный сигнал",["C.2"],.55)
    derived("RED","Появится красный сигнал",["GREEN"],"not")
    derived("SIGNAL","Будет один из двух сигналов",["GREEN","RED"],"or_disjoint")
    rel("partition",["GREEN","RED"],"SIGNAL","partition")
    node("BACKUP","Резерв эффективен",["A.1"],.5,method="neutral")
    node("INSPECT","Резерв недоступен при инспекции",["C.1"],.95,model="инспекция")
    p["contradictions"]=[dict(id="conflict",nodes=["A.1","C.1"],description="Разные описания состояния резерва. Момент переключения неизвестен.")]
    node("FEED","Готовность смешанного канала X",["TX","BACKUP"])
    node("RETURN","Готовность канала Y с обратной связью",["FEED","RX"])
    rel("mix-x",["RETURN","TX"],"FEED","mix",weight=.25)
    rel("mix-y",["FEED","RX"],"RETURN","mix",weight=.5)
    node("U","Резерв повторяет состояние дублёра",["BACKUP"])
    node("V","Дублёр повторяет состояние резерва",["U"])
    rel("u",["V"],"U","copy")
    rel("v",["U"],"V","copy")
    rel("inspection-note",["INSPECT"],"BACKUP","note","contradicts")
    node("QUESTION","В какой момент переключается резерв?",["C.1","A.1"],None,"research_question","unknown")
    db=apply(db,p)
    new=deepcopy(db)
    report=recalculate(new)
    new["recalculation_history"].append(report)
    seal(db,new,"engine","S2")
    return new

if __name__=="__main__":
    db=build()
    Path("knowledge.json").write_bytes(encode(db))
    patch=dict(base=digest(db),session=dict(id="S3",task="Проверить чувствительность к снижению готовности",started="2026-01-02T10:00:00Z",ended="2026-01-02T10:05:00Z",result="Условная оценка передатчика в сценарии обслуживания",questions=[]),updates=[dict(id="TX",ai_probability=.8,assumptions=["Сценарная оценка во время обслуживания"] )])
    Path("examples/session.json").write_bytes(encode(patch))
