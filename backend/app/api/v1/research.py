"""Retrospective, weak-label research endpoints. No alert or prediction writes."""
from datetime import date
from pathlib import Path
from functools import lru_cache
import json
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...models.entities import GroundsourceReport
from ..dependencies import paginate

router = APIRouter(prefix='/research', tags=['retrospective research'])
ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT/'ml/historical_reports_v2'

@router.get('/reports')
def reports(since: date|None=None, until: date|None=None, page:int=Query(1,ge=1), page_size:int=Query(50,ge=1,le=200), db:Session=Depends(get_db)):
    if since and until and since>until: raise HTTPException(422,'Invalid date interval')
    q=db.query(GroundsourceReport).order_by(GroundsourceReport.start_date.desc(),GroundsourceReport.uuid)
    if since: q=q.filter(GroundsourceReport.start_date>=since.isoformat())
    if until: q=q.filter(GroundsourceReport.start_date<=until.isoformat())
    total, rows=paginate(q,page,page_size)
    return {'total':total,'page':page,'page_size':page_size,'kind':'date-level reported polygons; not verified physical events', 'items':[{'uuid':r.uuid,'start_date':r.start_date,'end_date':r.end_date,'source_area_km2':r.source_area_km2,'ward_matches':r.ward_matches} for r in rows]}

@router.get('/reports/{uuid}')
def report_detail(uuid:str,db:Session=Depends(get_db)):
    r=db.get(GroundsourceReport,uuid)
    if not r: raise HTTPException(404,'Report not found')
    return {'uuid':r.uuid,'start_date':r.start_date,'end_date':r.end_date,'geometry_wkt':r.geometry_wkt,'source':'Groundsource reported polygon, not surveyed inundation extent'}

@lru_cache(maxsize=1)
def _scores():
    return pd.read_csv(OUT/'heldout_2025_predictions.csv')

@router.get('/day')
def research_day(day:date):
    if not date(2025,1,1)<=day<=date(2025,12,31): raise HTTPException(422,'Only archived 2025 evaluation dates available')
    try: data=_scores()
    except (OSError,ValueError) as e: raise HTTPException(503,'Archived research scores unavailable') from e
    rows=data[data.date==day.isoformat()]
    return {'date':day.isoformat(),'kind':'retrospective reused evaluation; not operational forecast', 'items':json.loads(rows.to_json(orient='records'))}

@router.get('/evaluation')
def evaluation():
    try: return json.loads((OUT/'evaluation.json').read_text())
    except (OSError,ValueError) as e: raise HTTPException(503,'Research evaluation unavailable') from e

@router.get('/provenance')
def provenance():
    try: return json.loads((ROOT/'data/research_provenance.json').read_text())
    except (OSError,ValueError) as e: raise HTTPException(503,'Research provenance unavailable') from e
