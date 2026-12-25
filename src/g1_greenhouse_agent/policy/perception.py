from typing import Protocol,Sequence
from ..model import Detection
class VLMRanker(Protocol):
    def rank(self,candidate_ids: list[str])->list[str]: ...
def apply_auxiliary_ranking(detections: Sequence[Detection],ranker: VLMRanker|None):
    ordered=list(detections)
    if ranker is None or not ordered: return ordered
    known={d.target_id for d in ordered}; requested=[x for x in ranker.rank([d.target_id for d in ordered]) if x in known]; rank={x:i for i,x in enumerate(requested)}
    return sorted(ordered,key=lambda d:(rank.get(d.target_id,len(rank)),d.distance))
