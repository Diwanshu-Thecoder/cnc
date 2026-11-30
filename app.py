"""Local research-only CNC energy DSS. No machine control or external connections."""
import argparse, json, math, io, tempfile, zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np
import joblib

FILES={'X-axis':'x_axis_selected.joblib','Z-axis':'z_axis_selected.joblib','Spindle':'spindle_selected.joblib'}
FIELDS={'X-axis':['Elapsed_Time_s','Nominal_Time_s','Speed_RPM','Feed_Rate'],'Z-axis':['Elapsed_Time_s','Nominal_Time_s','Speed_RPM','Feed_Rate'],'Spindle':['Elapsed_Time_s','Speed_RPM']}
class DSS:
    def __init__(self, folder):
        folder=Path(folder)
        self.manifest=json.loads((folder/'manifest.json').read_text())
        self.models={c:joblib.load(folder/f) for c,f in FILES.items()}
        for c,p in self.models.items():
            if not set(p['features']) <= set(FIELDS[c]) or not set(FIELDS[c]) <= set(p['bounds']):
                raise ValueError('Unexpected model schema: '+c)
    def metadata(self):
        return {c:{'model':p['model_name'],'features':p['features'],'bounds':p['bounds']} for c,p in self.models.items()}
    def predict(self, inputs):
        c=inputs.get('component')
        if c not in self.models: raise ValueError('Select a valid component.')
        p=self.models[c]; vals={}
        for f in FIELDS[c]:
            try: v=float(inputs[f])
            except (KeyError,TypeError,ValueError): raise ValueError(f+' must be numeric.')
            lo,hi=p['bounds'][f]
            if not math.isfinite(v) or v<0 or (f!='Elapsed_Time_s' and v<=0): raise ValueError(f+' is invalid.')
            if not (f=='Elapsed_Time_s' and v==0) and not lo<=v<=hi: raise ValueError(f'{f} outside observed range [{lo}, {hi}].')
            vals[f]=v
        t=vals['Elapsed_Time_s']
        if t>10000: raise ValueError('Duration exceeds software limit.')
        grid=np.unique(np.r_[np.arange(0,math.floor(t)+1,dtype=float),t])
        x=np.array([[s if f=='Elapsed_Time_s' else vals[f] for f in p['features']] for s in grid])
        raw=np.asarray(p['estimator'].predict(x),float)
        if raw.shape!=grid.shape or not np.isfinite(raw).all(): raise ValueError('Model returned invalid predictions.')
        anchored=raw.copy(); anchored[0]=0
        energy=np.maximum.accumulate(np.maximum(anchored,0))
        return {'component':c,'model':p['model_name'],'inputs':vals,'features':p['features'],'energy_Wh':float(energy[-1]),'energy_kWh':float(energy[-1]/1000),'curve':[[float(a),float(b)] for a,b in zip(grid,energy)],'guard_changes':int(np.sum(np.abs(raw-energy)>1e-9)),'status':'Provisional; same-machine research model. Marginal ranges do not establish joint-condition coverage.'}

def export_xlsx(scenarios, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.chart import LineChart, Reference

    wb = Workbook()
    ws = wb.active
    ws.title = 'Scenario summary'
    headers = [
        'Scenario', 'Component', 'Model', 'Elapsed (s)', 'Nominal (s)', 'Speed (rpm)', 'Feed setting',
        'Predicted component energy (Wh)', 'Predicted component energy (kWh)', 'Guard changes',
        'Accepted parts', 'Total parts', 'Quality check', 'Quality rule', 'Required output (parts/h)',
        'Actual boundary energy (Wh)', 'Actual output (parts/h)', 'Energy per accepted part (Wh)',
        'Energy basis', 'Material / grade', 'Tool / wear', 'Workpiece / part', 'Coolant', 'Machine state',
        'Measurement boundary', 'Meter / sensor ID', 'Calibration date', 'Run / repetition ID', 'Status'
    ]
    ws.append(headers)
    for i, result in enumerate(scenarios, 1):
        values = result['inputs']
        outcome = result.get('outcome') or {}
        context = result.get('context') or {}
        accepted = outcome.get('accepted_parts')
        total = outcome.get('total_parts')
        rate = (accepted * 3600 / values['Elapsed_Time_s']) if accepted is not None and values['Elapsed_Time_s'] > 0 else None
        actual_energy = outcome.get('boundary_energy_Wh')
        wh_per_good = ((actual_energy if actual_energy is not None else result['energy_Wh']) / accepted) if accepted else None
        basis = 'Measured boundary energy' if actual_energy is not None else ('Predicted component energy' if accepted else '')
        ws.append([
            i, result['component'], result['model'], values['Elapsed_Time_s'], values.get('Nominal_Time_s'),
            values.get('Speed_RPM'), values.get('Feed_Rate'), result['energy_Wh'], result['energy_kWh'],
            result['guard_changes'], accepted, total, outcome.get('quality_status'), outcome.get('quality_rule'), outcome.get('required_rate'),
            actual_energy, rate, wh_per_good, basis, context.get('material'), context.get('tool'),
            context.get('workpiece'), context.get('coolant'), context.get('machine_state'),
            context.get('boundary'), context.get('meter'), context.get('calibration_date'), context.get('run_id'), result['status']
        ])
    for cell in ws[1]:
        cell.fill = PatternFill('solid', fgColor='17365D')
        cell.font = Font(bold=True, color='FFFFFF')
        cell.alignment = Alignment(wrap_text=True, vertical='center')
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for col in range(1, len(headers) + 1):
        ws.column_dimensions[ws.cell(1, col).column_letter].width = min(max(len(headers[col - 1]) + 2, 14), 32)
    ws.column_dimensions['AB'].width = 72
    ws.row_dimensions[1].height = 48
    for row in ws.iter_rows(min_row=2):
        row[-1].alignment = Alignment(wrap_text=True, vertical='top')

    for i, result in enumerate(scenarios, 1):
        curve = wb.create_sheet(f'Curve {i}')
        curve.append(['Elapsed time (s)', 'Cumulative energy (Wh)'])
        for point in result['curve']:
            curve.append(point)
        for cell in curve[1]:
            cell.fill = PatternFill('solid', fgColor='17365D')
            cell.font = Font(bold=True, color='FFFFFF')
        curve.freeze_panes = 'A2'
        curve.column_dimensions['A'].width = 22
        curve.column_dimensions['B'].width = 30
        chart = LineChart()
        chart.title = 'Predicted cumulative component energy'
        chart.y_axis.title = 'Energy (Wh)'
        chart.x_axis.title = 'Elapsed time (s)'
        chart.add_data(Reference(curve, min_col=2, min_row=1, max_row=curve.max_row), titles_from_data=True)
        chart.set_categories(Reference(curve, min_col=1, min_row=2, max_row=curve.max_row))
        chart.height = 8
        chart.width = 14
        curve.add_chart(chart, 'D2')
    wb.save(path)

def handler(dss):
    class Handler(BaseHTTPRequestHandler):
        def send(self,status,content,kind='application/json',filename=None):
            self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(content)))
            if filename:self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
            self.end_headers();self.wfile.write(content)
        def do_GET(self):
            if self.path=='/': self.send(200,Path(__file__).with_name('index.html').read_bytes(),'text/html; charset=utf-8')
            elif self.path=='/metadata': self.send(200,json.dumps(dss.metadata()).encode())
            else:self.send(404,b'{"error":"Not found"}')
        def do_POST(self):
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=500000:raise ValueError('Invalid request length')
                v=json.loads(self.rfile.read(size))
                if self.path=='/predict':self.send(200,json.dumps(dss.predict(v)).encode())
                elif self.path=='/excel':
                    if not isinstance(v,list) or not 1<=len(v)<=50:raise ValueError('Export 1–50 run records.')
                    results=[]
                    for item in v:
                        if isinstance(item,dict) and 'request' in item:
                            result=dss.predict(item['request']);result['outcome']=item.get('outcome',{});result['context']=item.get('context',{});results.append(result)
                        else: results.append(dss.predict(item))
                    with tempfile.TemporaryDirectory() as tmp:
                        p=Path(tmp)/'DSS_results.xlsx';export_xlsx(results,p);self.send(200,p.read_bytes(),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','DSS_results.xlsx')
                else:self.send(404,b'{"error":"Not found"}')
            except (ValueError,TypeError,KeyError) as e:self.send(400,json.dumps({'error':str(e)}).encode())
            except Exception as e:self.send(500,json.dumps({'error':'Prediction or export failed: '+str(e)}).encode())
    return Handler
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--models',default='models');p.add_argument('--port',type=int,default=8765);a=p.parse_args()
    print('Loading trusted Step 15 models only. Never load untrusted joblib files.')
    dss=DSS(a.models);print(f'Open http://127.0.0.1:{a.port}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',a.port),handler(dss)).serve_forever()
