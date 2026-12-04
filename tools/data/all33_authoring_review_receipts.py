"""Persist root's explicit nearest-neighbor content review; never label negatives."""
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage

# Queue order was read in full. Bind transferred decisions to both exact texts,
# not to mutable numeric slots. This is a self-review, not independent review.
REASONS = [
 'Diplomatic individual documents versus organization exemption: different subject and obligation.',
 'Six-plus axles at 40/42 tonnes versus five axles at 38: different qualifying configuration.',
 'Same axle class but disjoint kingpin-distance intervals and 40/42 versus 44 tonnes.',
 'Vehicle property insurance versus construction-worker bodily insurance; Article48 is outside road scope.',
 'Car property100m versus motorcycle property50m; retain vehicle class in question.',
 'Application-file price versus bid increment500k.',
 'Application-file price versus auction starting price50m.',
 'Application-file price100k/50k versus organization payment10k/2k.',
 'Electric motor power definition versus cargo-cover obligation.',
 'Motor power versus validity of a legacy driving licence.',
 'Motor power versus commencement date of the law.',
 'Electric cargo-quad definition versus list of priority vehicles.',
 'Organization exemption versus documents presented by exempt individuals.',
 'Specific Ministry reward expenditure versus general decree scope.',
 'Reward expenditure versus local night/overtime allowance.',
 'Report to authorize an examination versus report an examination disruption.',
 'Motorcycle property50m versus car property100m.',
 'Definition of winning bid amount versus annulment after death and refund timing.',
 'Definition of winning bid amount versus issuance of invoice/confirmation.',
 'Definition of winning bid amount versus inheritance/refund after death.',
 'Raw DAT device-to-school transfer versus management DAT school-to-Directorate transfer.',
 'D2 over16-to29 seats versus D1 over8-to16; driver excluded in both.',
 'Passenger-quad lifetime20years versus electronic-contract car lifetime12years.',
 'Passenger-quad lifetime versus route-bus lifetime; same20years with different vehicle/operation.',
 'Passenger-quad lifetime versus passenger-quad badge.',
 'Passenger-quad lifetime versus cargo-quad badge.',
 'Highway-control trigger versus vehicle-fire trigger; identical sign values are NOT zero-fact negatives.',
 'TT155 fee exclusions versus identity of fee collector.',
 'TT155 fee exclusions versus general fee payer definition.',
 'Fee scope versus transitional validity of special-machine registration.',
 'Six-plus axles distance>4.5-to6.5m44tonnes versus five axles3.2-to4.5m38tonnes.',
 'Six-plus axles>4.5-to6.5m44 versus3.2-to4.5m40/42.',
 'Auction organization payment versus bid increment.',
 'Auction organization payment versus starting price.',
 'Auction organization payment versus which plates may be auctioned.',
 'Organization payment versus price of application file.',
 'Management DAT school-to-Directorate data versus software supplied Directorate-to-Department.',
 'School-to-Directorate management DAT versus Department-to-Directorate listed data/reporting date; source-relative edition only.',
 'Management DAT transfer versus raw DAT device-to-school transfer.',
 'Cargo-quad badge versus passenger-quad badge; retain exact vehicle class.',
 'Cargo-quad badge versus passenger-quad lifetime.',
 'Vehicle-fire trigger versus highway-control trigger; shared sign facts cannot be automatic negatives.',
 'TT40 price-service applicability versus ND166 inspection-business applicability; different legal operation.',
 'Specific local overtime expenditure versus general decree scope.',
 'Local overtime expenditure versus Ministry reward expenditure.',
 'Five-axle interval3.2-to4.5m38tonnes versus six-plus interval>4.5-to6.5m44.',
 'Five-axle interval3.2-to4.5m38tonnes versus six-plus interval3.2-to4.5m40/42.',
 'Filing closes2days before auction versus refund3workingdays after complete papers.',
 'Filing deadline versus management of file-sale proceeds.',
 'Driver continuous4hour limit versus vehicle12year lifetime.',
 'Passenger-quad badge versus cargo-quad badge.',
 'Passenger-quad badge versus passenger-quad lifetime.',
 'D1 over8-to16 seats versus D2 over16-to29 seats.',
]
NEW = {
 'pair::a4e80ac0659e26f90025fc17': 'Cargo quad XE CHO HANG versus trucks/taxi tải XE TAI, with different badge and placement conditions.',
 'pair::7b86b765702d020399522662': 'Passenger quad XE CHO KHACH versus trucks/taxi tải XE TAI.',
 'pair::09483abe4df92e219a0ada46': 'Trucks/taxi tải XE TAI versus cargo quad XE CHO HANG.',
 'pair::9990452ac75126a69fd834bf': 'Trucks/taxi tải XE TAI versus passenger quad XE CHO KHACH.',
 'pair::ef85e54a8ba3a378f5836f18': 'General discoverer must notify authorities (clause4); road manager must repair/remedy/report encroachment (clause3c). Keep actor and action explicit; do not claim new document coverage.',
}

def main():
    old = ROOT / 'reports/all33-authoring-novelty-v1/manual-review-queue.jsonl'
    current = ROOT / 'reports/all33-authoring-novelty-v2/manual-review-queue.jsonl'
    prior = load_jsonl(old)
    assert len(prior) == len(REASONS) == 53
    decisions = {(r['target_fact'], r['reference_text']): reason for r, reason in zip(prior, REASONS)}
    receipts = []
    for pair in load_jsonl(current):
        reason = decisions.get((pair['target_fact'], pair['reference_text'])) or NEW.get(pair['pair_id'])
        if not reason:
            raise ValueError('unreviewed_pair:' + pair['pair_id'])
        receipts.append({'pair_id': pair['pair_id'], 'pair_sha256': sha_bytes(__import__('json').dumps(pair, ensure_ascii=False, sort_keys=True).encode()),
                         'verdict': 'DISTINCT_SCOPED_FACTS', 'reason': reason, 'reviewer': 'Codex /root',
                         'independent_review': False, 'negative_label_granted': False})
    write_stage(ROOT / 'reports/all33-authoring-review-receipts-v1',
                {'receipts.jsonl': receipts, 'summary.json': {'reviewed_pairs': len(receipts), 'independent': False,
                 'scope': 'Nearest-neighbor semantic review for bounded draft authoring, not exhaustive novelty or TRAIN certification.'}},
                schema='bounded-draft-novelty-receipts-v1', inputs=[old, current, __import__('pathlib').Path(__file__)], passed=True)

if __name__ == '__main__':
    main()
