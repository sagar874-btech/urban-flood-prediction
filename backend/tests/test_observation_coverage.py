import pandas as pd
import pytest
from app.ml.labels import apply_observation_coverage

def test_unknown_hours_not_negatives():
    df = pd.DataFrame({'zone_name':['Bellandur']*5,'time':pd.date_range('2024-01-01',periods=5,freq='h')})
    coverage=pd.DataFrame([dict(area='Bellandur',start_ist='2024-01-01 05:30',end_ist='2024-01-01 09:30',source_url='https://example.org/fixture',verified=True)])
    y=apply_observation_coverage(df,pd.Series([0,1,0,0,1]),coverage)
    assert y.iloc[:2].tolist()==[0,1] and y.iloc[2:].isna().all()
    coverage['verified']=False
    with pytest.raises(ValueError): apply_observation_coverage(df,pd.Series([0]*5),coverage)
