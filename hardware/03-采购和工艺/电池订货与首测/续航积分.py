"""M13 续航数据离线积分。仅读取电池供电期间仪表已导出的 CSV。"""
import argparse
import csv
from decimal import Decimal as D,InvalidOperation
from pathlib import Path
import json

COLUMNS=['t0_s','t1_s','avg_mA','avg_mW','peak_mA','min_SYS_mV','max_VBUS_mV','max_cell_C']

def integrate(rows):
    first=last=peak=sys_min=tmax=None
    mah=mwh=D(0)
    n=0;spikes=[];maxstep=D(0)
    for line,row in enumerate(rows,2):
        if not row or not any(v.strip()for v in row):continue
        if len(row)!=len(COLUMNS):raise ValueError(f'第 {line} 行字段数不等于 8')
        try:vals=[D(x.strip())for x in row]
        except InvalidOperation as e:raise ValueError(f'第 {line} 行要求完整数值，单位见表头')from e
        if not all(v.is_finite()for v in vals):raise ValueError(f'第 {line} 行有非有限数值')
        a,b,i,w,p,v,u,t=vals
        if a<0 or b<=a or (last is not None and last!=a):
            raise ValueError(f'第 {line} 行时间倒序、重叠或缺口')
        if min(i,w,p,v,u)<0 or p<i or (i==0)!=(w==0):
            raise ValueError(f'第 {line} 行放电符号、功率或峰值异常')
        if u>=4000:raise ValueError(f'第 {line} 行存在 USB 供电，不能计入独立电池续航')
        if (i and (w/i < D('1.8') or w/i>D('4.5'))) or v>D('4650'):
            raise ValueError(f'第 {line} 行请核对测量位置及单位')
        if first is None:first=a
        last=b
        step=b-a;maxstep=max(step,maxstep)
        mah+=i*step/D(3600);mwh+=w*step/D(3600)
        peak=max(peak,p)if peak is not None else p
        sys_min=min(sys_min,v)if sys_min is not None else v
        tmax=max(tmax,t)if tmax is not None else t
        if u>500:spikes.append(line)
        n+=1
    if not n:raise ValueError('无实测区间，空白模板不能作为结果')
    seconds=last-first
    return {'区间数':n,'记录覆盖_s':float(seconds),'记录覆盖_h':round(float(seconds/D(3600)),6),
            '放电量_mAh':round(float(mah),6),'耗能_Wh':round(float(mwh/D(1000)),6),
            '平均电流_mA':round(float(mah*3600/seconds),5),'平均功率_mW':round(float(mwh*3600/seconds),5),
            '记录峰值_mA':float(peak),'SYS记录最小值_mV':float(sys_min),
            '记录最高包温_C':float(tmax),'最大记录区间_s':float(maxstep),
            '需复查VBUS残留区间数':len(spikes),
            '提示':'仅为记录覆盖时间与积分结果。核对起止事件、断开 USB、仪表量程、缺失和复位后再判定。'}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv_path',type=Path)
    options=parser.parse_args()
    try:
        with options.csv_path.open('r',encoding='utf-8-sig',newline='')as f:
            reader=csv.reader(f)
            if next(reader,None)!=COLUMNS:raise ValueError('表头应与随附模板一致')
            result=integrate(reader)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,InvalidOperation,OSError,UnicodeError,csv.Error)as e:
        parser.exit(2,f'记录需复查。{e}\n')
