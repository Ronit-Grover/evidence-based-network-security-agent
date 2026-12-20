"""Offline evaluator. The agent never reads this module or labels."""
import argparse,json,statistics,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main(run,truth,out):
    y={r['case_id']:r for r in json.loads(truth.read_text())}; records=[]; inference_times=[]; generation_tps=[]
    for p in sorted(run.glob('case-*/assessment.json')):
        a=json.loads(p.read_text());m=json.loads((p.parent/'metrics.json').read_text()); t=y[a['case_id']]
        pred=a['detector']['prediction'] if a['detector'] else None
        label=a['suspected_class']; good=a['status']=='accepted'; correct=good and label==t['label']
        refs=a['evidence'];trace=[json.loads(x) for x in (p.parent/'trace.jsonl').read_text().splitlines()]
        for event in trace:
            if event['kind']=='llm':
                inference_times.append(event['latency_s'])
                md=event['metadata']
                if md.get('eval_duration',0)>0 and md.get('eval_count',0)>0:generation_tps.append(md['eval_count']/(md['eval_duration']/1e9))
        valid_ids=set()
        for e in trace:
            if e['kind']=='tool' and e['success']:
                if e['action']=='detect':valid_ids.add(e['output']['id'])
                elif e['action'].startswith('explain:'):valid_ids.update(e['output']['selected'])
                else:valid_ids.update(e['output'])
        contract=good and len(refs)==4 and set(refs)<=valid_ids
        finals=[]
        for event in trace:
            if event['kind']=='llm':
                try:
                    parsed=json.loads(event['response']);action=parsed.get('action','')
                    if action.startswith('finish:'):finals.append(action.split(':',1)[1])
                except (ValueError,AttributeError,TypeError):pass
        raw_final=finals[-1] if finals else None
        selected=a.get('selected_action') or {}
        o=refs.get(selected.get('observation'),{});e=refs.get(selected.get('attribution'),{});k=refs.get(selected.get('knowledge'),{})
        target=(pred if label=='insufficient' else label)
        related={'benign':{'benign','connection'},'bruteforce':{'bruteforce','ftp','connection'},'probe':{'probe','ftp','connection'},'ddos':{'ddos','dos','connection'},'dos':{'dos','ddos','connection'},'web':{'web','connection'}}
        record_checks={'attribution_target_valid':good and e.get('target')==target,'observation_matches_attribution_feature':good and o.get('feature')==e.get('feature'),'knowledge_topic_related':good and k.get('topic') in related.get(target,set()),'selected_attribution_positive':good and e.get('value',0)>0}
        records.append({'case_id':a['case_id'],'true':t['label'],'stratum':t['selection'],'rf_prediction':t['prediction'],'actual_rf_prediction':pred,'rf_correct':t['prediction']==t['label'],'rf_matches_saved':pred==t['prediction'],'agent_class':label,'agent_correct':correct,'raw_last_final_class':raw_final,'raw_classification_correct':raw_final==t['label'],'raw_final_attempts':len(finals),'accepted':good,'valid_refs':contract,'abstained':good and label=='insufficient','execution_failure':not good,'all_tools':a['all_tools'],'override':a['override'],'correct_override':a['override'] and correct and not t['prediction']==t['label'],'incorrect_override':a['override'] and not correct,'tool_successes':sum(e['kind']=='tool' and e['success'] for e in trace),'tool_attempts':sum(e['kind']=='tool' for e in trace),**record_checks,**m})
    def counts(k):return sum(bool(r[k]) for r in records)
    n=len(y);metrics={k:counts(k) for k in ['rf_correct','rf_matches_saved','agent_correct','raw_classification_correct','accepted','valid_refs','abstained','execution_failure','all_tools','override','correct_override','incorrect_override','attribution_target_valid','observation_matches_attribution_feature','knowledge_topic_related','selected_attribution_positive']}
    metrics.update(n_expected=n,n_completed=len(records),rf_correct_expected=sum(t['prediction']==t['label'] for t in y.values()),agent_accuracy=counts('agent_correct')/n,tool_successes=sum(r['tool_successes'] for r in records),tool_attempts=sum(r['tool_attempts'] for r in records))
    if records:
        metrics.update(median_wall_s=statistics.median(r['wall_s'] for r in records),total_input_tokens=sum(r['input_tokens'] for r in records),total_output_tokens=sum(r['output_tokens'] for r in records),min_available_mib=min(r['min_available_mib'] for r in records),peak_harness_rss_mib=max(r['peak_harness_rss_mib'] for r in records),mean_llm_calls=statistics.mean(r['llm_calls'] for r in records))
    if inference_times:metrics.update(median_llm_call_s=statistics.median(inference_times),median_generation_tokens_s=statistics.median(generation_tps) if generation_tps else None,total_tool_s=sum(r['tool_time_s'] for r in records),total_rejections=sum(r['rejections'] for r in records))
    report={'method':'Fresh validation only, one seeded random and one bottom-margin-quartile sample per true class; no sampled final test cases. Accuracy denominator includes abstentions and failures. Not representative prevalence. Factual claims are deterministically rendered; semantic adequacy requires separate human review.','metrics':metrics,'rows':records}
    out.write_text(json.dumps(report,indent=2));print(json.dumps(metrics,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--truth',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();main(a.run,a.truth,a.out)
