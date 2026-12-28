"""
TOUR-GAP 지수 계산: 양양군 vs 신안군

세 축을 연도별로 결합해 "공급이 수요를 앞질렀는가"를 정량화한다.
- 수요압력지수: 방문자수(연인원), 2019=100 기준 지수
- 공급압력지수: 숙박시설 누적 신규개업 수(2017년부터 누적), 2019=100 기준 지수
- TOUR-GAP: 공급압력지수 - 수요압력지수 (양(+)이면 공급이 수요보다 빠르게 증가)
- 체류성과: 숙박방문자비율(%), 평균체류시간(분) 실측값 (검증용 결과 변수)
"""
import pandas as pd
import numpy as np

visitors = pd.read_csv("data/visitors_yearly.csv")
stay = pd.read_csv("data/stay_performance_yearly.csv")
openings = pd.read_csv("data/lodging_openings_yearly.csv")

# A missing region-year is not evidence of zero openings. An explicit zero is valid.
# Reject duplicate observation keys and malformed counts before publishing results.
for frame, keys in [(visitors, ["region", "year"]),
                    (openings, ["region", "year", "business_type"]),
                    (stay, ["region", "year"])]:
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise ValueError(f"Missing or duplicate observation key: {keys}")
for frame, column in [(visitors, "visitors_annual"), (openings, "openings")]:
    values = pd.to_numeric(frame[column], errors="raise")
    if (~np.isfinite(values) | (values < 0) | (values % 1 != 0)).any():
        raise ValueError(f"Invalid count: {column}")
    frame[column] = values

results = []
for region in ["양양군", "신안군"]:
    v = visitors[visitors.region == region].set_index("year")["visitors_annual"]
    baseline = v.get(2019)
    if baseline is None or baseline <= 0:
        raise ValueError(f"Missing or zero visitor baseline: {region}")
    v_index = (v / baseline * 100).round(1)

    op = openings[openings.region == region].groupby("year")["openings"].sum()
    # 2017~2019 누적을 2019년 공급 기준선으로 사용
    annual = op.reindex(range(2017, 2026))
    # Unknown annual counts make subsequent cumulative counts unknown as well.
    cum = annual.cumsum(skipna=False)
    baseline_supply = cum.loc[2019]
    supply_index = (cum / baseline_supply * 100).round(1) if pd.notna(baseline_supply) and baseline_supply > 0 else cum * np.nan

    for year in range(2019, 2026):
        row = {
            "region": region,
            "year": year,
            "visitor_index": v_index.get(year),
            "supply_cum_openings": int(cum.loc[year]) if pd.notna(cum.loc[year]) else None,
            "supply_index": supply_index.get(year),
        }
        row["tour_gap"] = (
            round(row["supply_index"] - row["visitor_index"], 1)
            if pd.notna(row["supply_index"]) and pd.notna(row["visitor_index"])
            else None
        )
        row["supply_data_status"] = (
            "missing_annual_count" if pd.isna(annual.loc[year]) else
            "incomplete_history" if pd.isna(cum.loc[year]) else
            "invalid_baseline" if pd.isna(supply_index.loc[year]) else
            "reported"
        )
        results.append(row)

gap_df = pd.DataFrame(results)
merged = gap_df.merge(stay, on=["region", "year"], how="left", validate="one_to_one")

print(merged.to_string(index=False))
merged.to_csv("data/tourgap_index_merged.csv", index=False, encoding="utf-8-sig")
print("\nSaved -> data/tourgap_index_merged.csv")
