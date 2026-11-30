import numpy as np, pandas as pd, pytest
from app.ml.labels import event_window, hist_flood_freq, label_events, label_rain_exceedance, load_events

def _df(hours=96):
    t = pd.date_range("2022-09-01", periods=hours, freq="h")
    rows = []
    for z in ("Bellandur", "Hebbal"):
        rain = np.zeros(hours); rain[50:53] = 20 if z == "Bellandur" else 0  # storm at hour 50-52 only in Bellandur
        rows.append(pd.DataFrame({"zone_name": z, "time": t, "precip_mm": rain}))
    return pd.concat(rows, ignore_index=True)

def _events(tmp_path, text):
    p = tmp_path / "e.csv"; p.write_text(text); return load_events(p)

def test_ist_to_utc_conversion(tmp_path):
    ev = _events(tmp_path, "date,area,start_hour,end_hour\n2022-09-05,Bellandur,6,9\n")
    s, e, approx = event_window(ev.iloc[0])
    assert str(s) == "2022-09-05 00:30:00" and str(e) == "2022-09-05 03:30:00" and not approx   # IST = UTC+5:30

def test_label_window_and_zone_isolation(tmp_path):
    df = _df(); ev = _events(tmp_path, "date,area,start_hour,end_hour\n2022-09-03,Bellandur,12,14\n")  # 06:30-08:30 UTC
    y, rep = label_events(df, ev)
    pos = df[y == 1]
    assert set(pos.zone_name) == {"Bellandur"} and rep["matched"] == 1
    # window: label at t if event overlaps (t, t+3h]  -> from 03:30-3h to 08:30 on 2022-09-03
    assert pos.time.min() == pd.Timestamp("2022-09-03 03:30").ceil("h") and pos.time.max() < pd.Timestamp("2022-09-03 08:30")

def test_day_only_event_is_centred_on_rain_peak(tmp_path):
    df = _df(); ev = _events(tmp_path, "date,area\n2022-09-03,Bellandur\n")   # storm at 2022-09-03 02:00-04:00 UTC
    y, rep = label_events(df, ev)
    assert rep["approximate_timing"] == 1 and 0 < y.sum() < 10      # a few hours, not the whole day

def test_unmatched_and_out_of_range_reported(tmp_path):
    ev = _events(tmp_path, "date,area,start_hour,end_hour\n2022-09-03,Narnia,1,2\n2030-01-01,Hebbal,1,2\n")
    y, rep = label_events(_df(), ev)
    assert y.sum() == 0 and rep["unmatched_areas"] == ["Narnia"] and rep["outside_weather_range"] == 1

def test_bad_hours_rejected(tmp_path):
    with pytest.raises(ValueError): _events(tmp_path, "date,area,start_hour,end_hour\n2022-09-03,Bellandur,30,31\n")

def test_hist_freq_uses_only_pre_cutoff_events(tmp_path):
    ev = _events(tmp_path, "date,area\n2020-06-01,Bellandur\n2021-06-01,Bellandur\n2023-06-01,Hebbal\n2023-07-01,Hebbal\n")
    f = hist_flood_freq(ev, ["Bellandur", "Hebbal"], pd.Timestamp("2022-01-01"), years=2)
    assert f["Bellandur"] == 1.0 and f["Hebbal"] == 0.0     # 2023 events must not leak into the prior

def test_rain_exceedance_label_is_forward_looking_and_nan_at_end():
    df = _df(); y = label_rain_exceedance(df, 30)
    b = df[df.zone_name == "Bellandur"].reset_index(drop=True); yb = y[df.zone_name == "Bellandur"].reset_index(drop=True)
    assert list(yb.iloc[46:53]) == [0, 0, 1, 1, 1, 0, 0] and np.isnan(yb.iloc[-1])   # y(t)=sum(t+1..t+3)>=30 -> t=48,49,50
