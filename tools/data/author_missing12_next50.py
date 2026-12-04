"""Author only the already authorized source-relative slots; no admission."""
import json
from pathlib import Path
from collections import Counter
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import check_authoring_preflight


QA=[
 ('Theo bản nguồn NĐ165/2024, xây dựng công trình hạ tầng trong phạm vi bảo vệ đường bộ phải thực hiện những thủ tục xây dựng nào?', 'Lập, thẩm tra, thẩm định, phê duyệt dự án đầu tư hoặc báo cáo kinh tế - kỹ thuật, thiết kế, thi công xây dựng và lắp đặt theo pháp luật xây dựng.'),
 ('Theo NĐ165/2024, dự án hạ tầng đô thị có cả đường bộ và hạ tầng kỹ thuật dùng chung có thuộc trường hợp đầu tư kết hợp không?', 'Có. Đây là một trường hợp đầu tư xây dựng hạ tầng kỹ thuật sử dụng chung kết hợp với công trình đường bộ được liệt kê tại điểm a khoản1 Điều15.'),
 ('Theo NĐ165/2024, công trình hạ tầng dùng chung đã hết vị trí lắp đặt thì có được lắp thêm công trình hạ tầng khác không?', 'Không. Trường hợp không còn vị trí lắp đặt thêm là một trường hợp bị loại trừ theo điểm b khoản1 Điều16.'),
 ('Theo NĐ165/2024, quản lý và bảo trì công trình hạ tầng kỹ thuật dùng chung phải tuân theo những nhóm quy định nào?', 'Các quy định được dẫn chiếu của Luật Đường bộ; pháp luật về phòng cháy, chữa cháy; bảo trì công trình xây dựng; pháp luật khác có liên quan và Nghị định này.'),
 ('Theo NĐ165/2024, nội dung tổ chức giao thông khi quy hoạch có nêu kết nối với những đầu mối hàng không, cảng và đường sắt nào?', 'Cảng hàng không, sân bay, cảng biển, cảng đường thủy nội địa và ga đường sắt.'),
 ('Theo NĐ165/2024, khi lập dự án hoặc thiết kế đường bộ có phải xác định phương án báo hiệu và chiếu sáng không?', 'Có. Nội dung được liệt kê bao gồm phương án bố trí báo hiệu đường bộ và chiếu sáng đường bộ.'),
 ('Theo NĐ165/2024, hồ sơ phục vụ thẩm tra, thẩm định an toàn giao thông gồm nhóm hồ sơ xây dựng nào?', 'Hồ sơ, tài liệu để lập, thẩm định dự án đầu tư xây dựng và thiết kế xây dựng công trình đường bộ theo pháp luật xây dựng.'),
 ('Theo bản nguồn NĐ168/2024, lái ô tô có thiết kế kính chắn gió nhưng thiếu kính hoặc kính vỡ không tác dụng bị phạt bao nhiêu?', 'Từ200.000 đến400.000 đồng theo khoản1 Điều13 của bản nguồn.'),
 ('Theo bản nguồn NĐ168/2024, lái mô tô thiếu đăng ký xe và không có giấy tờ thay thế hợp lệ bị phạt bao nhiêu?', 'Từ2.000.000 đến3.000.000 đồng theo điểm a khoản2 Điều14 của bản nguồn.'),
 ('Theo bản nguồn NĐ168/2024, người lái xe máy chuyên dùng không có chứng nhận bảo hiểm bắt buộc bị phạt bao nhiêu?', 'Từ400.000 đến600.000 đồng theo khoản1 Điều19 của bản nguồn.'),
 ('Theo bản nguồn NĐ168/2024, ô tô chở đất đá hoặc phế thải không che đậy hoặc vẫn rơi vãi bị phạt bao nhiêu?', 'Từ2.000.000 đến4.000.000 đồng theo điểm a khoản2 Điều17 của bản nguồn.'),
 ('Theo bản nguồn NĐ168/2024, người từ đủ14 đến dưới16 tuổi lái mô tô bị xử phạt bằng hình thức nào?', 'Phạt cảnh cáo theo khoản1 Điều18 của bản nguồn.'),
 ('Theo bản nguồn NĐ168/2024, tài xế không hướng dẫn hành khách đứng, nằm, ngồi đúng vị trí trong ô tô bị phạt bao nhiêu?', 'Từ100.000 đến200.000 đồng theo khoản1 Điều20 của bản nguồn.'),
 ('Theo bản nguồn NĐ168/2024, xe tải không phải xi téc chất lỏng chở vượt trọng tải trên10% đến30% bị phạt bao nhiêu?', 'Từ800.000 đến1.000.000 đồng đối với người điều khiển theo điểm a khoản2 Điều21 của bản nguồn.'),
 ('Theo bản nguồn NĐ168/2024, cá nhân và tổ chức xếp hàng lên ô tô thường vượt trọng tải trên10% đến50% bị phạt thế nào?', 'Cá nhân bị phạt500.000–1.000.000 đồng; tổ chức bị phạt1.000.000–2.000.000 đồng. Ngưỡng này không áp dụng cho xe xi téc chở chất lỏng.'),
 ('Theo TT47/2024, miễn kiểm định lần đầu có phải đưa xe đến cơ sở đăng kiểm để kiểm tra không?', 'Không. Cơ sở đăng kiểm lập hồ sơ để cấp giấy và tem kiểm định mà chủ xe không phải đưa xe đến kiểm tra, đánh giá.'),
 ('Theo TT47/2024, có thể kiểm định hoặc miễn kiểm định lần đầu ở bất kỳ cơ sở đăng kiểm nào trên cả nước không?', 'Có. Việc kiểm định hoặc miễn kiểm định lần đầu xe cơ giới, xe máy chuyên dùng được thực hiện ở bất kỳ cơ sở đăng kiểm nào trên phạm vi cả nước.'),
 ('Theo TT47/2024, hồ sơ miễn kiểm định lần đầu nộp mấy bộ và bằng cách nào?', 'Nộp01 bộ hồ sơ trực tiếp tại cơ sở đăng kiểm hoặc qua hệ thống trực tuyến tại https://mienkd.vr.org.vn.'),
 ('Theo TT47/2024, khi cấp lại giấy hoặc tem kiểm định do sai thông tin, hỏng hoặc mất có phải mang xe kiểm tra lại không?', 'Không. Chủ xe không phải mang xe đến cơ sở đăng kiểm để kiểm tra, đánh giá lại.'),
 ('Theo TT47/2024, giấy hoặc tem kiểm định sai thông tin được cấp lại khi nào và bản sai xử lý ra sao?', 'Cấp lại trong ngày kể từ khi nhận được hồ sơ, đồng thời thu lại giấy hoặc tem kiểm định bị sai.'),
 ('Theo bản nguồn TT79/2024, xe được đăng ký cần đáp ứng điều kiện nguồn gốc và tiêu chuẩn gì?', 'Xe có nguồn gốc hợp pháp, bảo đảm tiêu chuẩn chất lượng an toàn kỹ thuật và bảo vệ môi trường.'),
 ('Theo bản nguồn TT79/2024, ai quyết định và thông báo việc tiếp nhận đăng ký xe ngoài giờ, ngày nghỉ hoặc ngày lễ?', 'Giám đốc Công an cấp tỉnh quyết định và thông báo công khai khi cần thiết.'),
 ('Theo bản nguồn TT79/2024, ai chịu trách nhiệm về tính hợp pháp của xe và hồ sơ đăng ký?', 'Chủ xe chịu trách nhiệm trước pháp luật về tính hợp pháp của xe và hồ sơ xe; phải kê khai trung thực, đầy đủ, chính xác.'),
 ('Theo bản nguồn TT79/2024, cấp mới, đổi hoặc đăng ký thay đổi chủ xe có thời hạn giải quyết bao lâu?', 'Không quá02 ngày làm việc kể từ ngày nhận đủ hồ sơ hợp lệ.'),
 ('Theo bản nguồn TT79/2024, cá nhân đăng ký trực tuyến một phần không có chữ ký số thì ký giấy khai thế nào?', 'In giấy khai đăng ký xe từ cổng dịch vụ công, ký và ghi rõ họ, tên.'),
 ('Theo bản nguồn TT79/2024, xe tạm nhập của đối tượng miễn trừ ngoại giao không có dữ liệu hải quan dùng chứng nhận nguồn gốc nào?', 'Giấy tạm nhập khẩu xe theo quy định đối với chế độ tạm nhập, tái xuất của đối tượng được hưởng ưu đãi miễn trừ ngoại giao hoặc theo điều ước quốc tế liên quan.'),
 ('Theo bản nguồn TT79/2024, xe được miễn lệ phí trước bạ nhưng chưa có dữ liệu điện tử cần chứng từ gì?', 'Thông báo nộp lệ phí trước bạ của cơ quan quản lý thuế, trong đó có thông tin miễn lệ phí trước bạ.'),
 ('Theo bản nguồn TT65/2024, máy tính cho người dự kiểm tra phải kết nối WAN đến máy chủ ở đâu?', 'Kết nối mạng WAN Bộ Công an đến máy chủ đặt tại Cục Cảnh sát giao thông.'),
 ('Theo bản nguồn TT65/2024, camera phòng kiểm tra cần đáp ứng yêu cầu giám sát và bảo mật nào?', 'Giám sát toàn bộ hình ảnh phòng kiểm tra, có thiết bị lưu trữ hình ảnh; bảo đảm bảo mật và ngăn chặn truy cập trái phép từ bên ngoài.'),
 ('Theo bản nguồn TT65/2024, chưa kết nối WAN tại nơi kiểm tra thì lưu thông tin người dự kiểm tra bằng cách nào?', 'Cơ quan kiểm tra sử dụng thiết bị có chức năng lưu trữ thông tin bảo đảm an ninh, an toàn để phục vụ tổ chức kiểm tra.'),
 ('Theo bản nguồn TT65/2024, cán bộ kiểm tra kiến thức pháp luật phải có đồng thời hai loại giấy phép lái xe nào?', 'Giấy phép lái xe mô tô hạng A và giấy phép lái xe ô tô.'),
 ('Theo văn bản gốc TT65/2024, lịch kiểm tra phục hồi điểm được thông báo trước ít nhất bao nhiêu ngày làm việc?', 'Ít nhất02 ngày làm việc sau khi nhận đủ hồ sơ hợp lệ. Đây là quy định trong bản nguồn TT65, không phải kết luận về bản hợp nhất hiện hành.'),
 ('Theo TT105/2026, nếu thông tin người dự kiểm tra đã có trong căn cước điện tử thì đối chiếu thế nào?', 'Khai thác, sử dụng thông tin qua hệ thống định danh và xác thực điện tử trên Ứng dụng định danh quốc gia để đối chiếu với đơn đề nghị.'),
 ('Theo TT105/2026, phiên dịch cho người dự kiểm tra nước ngoài không đọc, viết tiếng Việt do ai thuê?', 'Có thể do cơ quan có thẩm quyền kiểm tra thuê hoặc do người dự kiểm tra tự thuê.'),
 ('Theo TT105/2026, người dân tộc thiểu số không đọc viết tiếng Việt, có A1 bị trừ hết điểm được kiểm tra bằng hình thức nào?', 'Được tổ chức kiểm tra riêng bằng hình thức hỏi–đáp, sử dụng phương pháp trắc nghiệm trên giấy theo trường hợp được quy định.'),
 ('Theo khoản6 Điều6 TT105/2026, ba khoản đầu của Điều6 được sửa tại Điều1 bắt đầu có hiệu lực ngày nào?', 'Ngày01 tháng7 năm2027; không phải mốc hiệu lực chung01 tháng7 năm2026.'),
 ('Theo phiên bản TT13/2025, người trúng đấu giá biển số được đăng ký tại những Phòng Cảnh sát giao thông nào?', 'Phòng Cảnh sát giao thông nơi tổ chức, cá nhân có trụ sở, cư trú hoặc Phòng Cảnh sát giao thông quản lý biển số trúng đấu giá đó.'),
 ('Theo phiên bản TT13/2025, chủ xe ở huyện không có đơn vị hành chính cấp xã có thể đăng ký tại cơ quan nào ngoài Phòng CSGT?', 'Đồn Công an được giao nhiệm vụ đăng ký xe.'),
 ('Theo phiên bản TT13/2025, xã từng được phân cấp đăng ký mô tô có được đăng ký ô tô và xe máy chuyên dùng không?', 'Có, cho tổ chức, cá nhân trong nước có trụ sở, cư trú tại địa phương; trừ các loại xe tại khoản1, khoản2 Điều4 được dẫn chiếu.'),
 ('Theo phiên bản TT13/2025, xã quá khả năng đăng ký xe thì đơn vị nào được giao hỗ trợ đăng ký theo cụm?', 'Công an cấp xã liền kề đã được phân cấp đăng ký xe hỗ trợ, bên cạnh Công an cấp xã đó trực tiếp đăng ký.'),
 ('Theo TT51/2025, người trúng đấu giá biển số chỉ được đến Phòng CSGT nơi cư trú để đăng ký phải không?', 'Không. Được chọn các cơ quan đăng ký xe trong tỉnh, thành phố nơi có trụ sở, cư trú hoặc Phòng Cảnh sát giao thông quản lý biển số trúng đấu giá.'),
 ('Theo TT51/2025, tổ chức và cá nhân trong nước có thể chọn những cơ quan nào để đăng ký xe trong tỉnh?', 'Phòng Cảnh sát giao thông hoặc Công an xã, phường, đặc khu trong tỉnh, thành phố theo khoản4 Điều4 được dẫn chiếu.'),
 ('Theo TT51/2025, Công an cấp xã có đăng ký xe có nguồn gốc tịch thu theo khoản4 Điều4 không?', 'Không. Xe có nguồn gốc tịch thu được loại trừ khỏi phạm vi đăng ký của Công an cấp xã tại khoản này.'),
 ('Theo NĐ238/2026, ô tô không kinh doanh vận tải khách chở trẻ dưới10 tuổi, cao dưới1,35m thiếu thiết bị an toàn bị xử phạt hình thức gì?', 'Phạt cảnh cáo theo khoản1a được bổ sung vào Điều6.'),
 ('Theo NĐ238/2026, xe hợp đồng dùng hợp đồng giấy đón hoặc chở khách không có tên trong danh sách đã ký có vi phạm không?', 'Có. Đón, chở người không có tên trong danh sách hành khách theo hợp đồng đã ký được liệt kê là hành vi vi phạm.'),
 ('Theo NĐ238/2026, xe hợp đồng đón trả công nhân không đúng địa điểm hợp đồng có được liệt kê là vi phạm không?', 'Có, theo điểm g khoản5 Điều20 được sửa đổi; giữ ngoại lệ hành vi tại khoản8 Điều20 được dẫn chiếu.'),
 ('Theo NĐ238/2026, xe vận tải khách hoặc vận tải nội bộ làm sai lệch dữ liệu thiết bị ghi hình người lái có được nêu là vi phạm riêng không?', 'Có. Làm sai lệch dữ liệu thiết bị ghi nhận hình ảnh người lái được liệt kê riêng với việc không lắp hoặc thiết bị không hoạt động.'),
 ('Theo Điều21 NĐ241/2026, nhà đầu tư đang khai thác trạm dừng nghỉ mà thực hiện mở rộng phải nộp giá trị nhượng quyền bằng cách nào?', 'Nộp giá trị nhận nhượng quyền kinh doanh theo quy định được dẫn chiếu bằng hình thức nộp tiền một lần vào ngân sách nhà nước.'),
 ('Theo Điều21 NĐ241/2026, thời hạn khai thác phần mở rộng trạm dừng nghỉ trong trường hợp cao tốc PPP cần đồng bộ với thời hạn nào?', 'Bảo đảm đồng bộ với thời hạn hợp đồng dự án đường cao tốc theo phương thức PPP trong trường hợp khoản3 Điều52a được bổ sung.'),
 ('Theo Điều21 NĐ241/2026, nếu các bước đàm phán mở rộng trạm dừng nghỉ không thành công thì lựa chọn nhà đầu tư theo pháp luật nào?', 'Theo pháp luật về lựa chọn nhà đầu tư thực hiện dự án có sử dụng đất.'),
]


def topic(doc):
    if doc in ('ND-165-2024','ND-241-2026'):return 'road_infrastructure'
    if doc in ('ND-168-2024','ND-238-2026'):return 'traffic_sanctions'
    if doc=='TT-47-2024-BGTVT':return 'inspection_technical'
    if doc in ('TT-65-2024-BCA','TT-105-2026-BCA'):return 'licence_point_recovery'
    return 'vehicle_registration'


def match_round(facts,components,forbidden):
    assigned={};owner={}
    def augment(i,seen):
        for j in sorted(range(50),key=lambda j:(j-i*13)%50):
            if j in seen or j==forbidden.get(i) or components[i]==components[j] or topic(facts[i]['instrument_id'])==topic(facts[j]['instrument_id']):continue
            seen.add(j)
            if j not in owner or augment(owner[j],seen):owner[j]=i;assigned[i]=j;return True
        return False
    for i in range(50):
        if not augment(i,set()):raise ValueError('cannot_assign_distinct_cross_topic_negatives')
    return assigned


def main():
    base=ROOT/'reports/missing12-bounded-train-v1'
    pf=check_authoring_preflight(reports_root=base,requested_count=50)
    if not pf['passed']:raise ValueError('authoring_not_authorized')
    facts=load_jsonl(ROOT/'reports/missing12-atomic-candidates-v1/atomic-candidates.jsonl')
    slots={r['unit_id']:r for r in load_jsonl(base/'05-allocation/question-slots.jsonl')}
    if len(QA)!=50:raise ValueError('expected50_manually_authored_pairs')
    tok_path=ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'
    tok=Tokenizer.from_file(str(tok_path));tok.no_truncation();tok.no_padding()
    questions=[]
    for i,(f,(query,answer)) in enumerate(zip(facts,QA),1):
        slot=slots[f['unit_id']];tokens=len(tok.encode(query,f['passage']).ids)
        if tokens>384:raise ValueError('pair384_overflow:'+str(i))
        questions.append(dict(id='missing12-next50-'+str(i).zfill(3),query=query,expected_answer=answer,
            required_facts=[dict(fact=answer,quote=f['source']['raw_quote'])],fact_id=f['fact_id'],unit_id=f['unit_id'],
            slot_id=slot['slot_id'],component_id=slot['component_id'],canonical_family=f['family'],instrument_id=f['instrument_id'],
            source_id=f['source_id'],source_md=f['source']['source_md'],source_sha256=f['source']['source_sha256'],
            source_char_start=f['source']['char_start'],source_char_end=f['source']['char_end'],
            source_quote_sha256=f['source']['quote_sha256'],positive_passage=f['passage'],positive_pair_tokens=tokens,
            physical_pages=f['physical_pages'],pdf_bindings=f['pdf_bindings'],source_locator=f['locator'],
            source_relative_only=True,current_law_certified=False,version_scope=f['version_scope'],train_admitted=False,
            negative_mining_kind='cross_topic_easy; independent_zero_fact_review_required',topic=topic(f['instrument_id'])))
    components=[q['component_id'] for q in questions]
    first=match_round(facts,components,{})
    second=match_round(facts,components,first);negatives=[]
    for i,q in enumerate(questions):
        for j in (first[i],second[i]):
            c=facts[j];tokens=len(tok.encode(q['query'],c['passage']).ids)
            if tokens>384:raise ValueError('negative_pair384_overflow')
            negatives.append(dict(query_id=q['id'],candidate_unit_id=c['unit_id'],candidate_passage=c['passage'],
                candidate_passage_sha256=sha_bytes(c['passage'].encode()),candidate_family=c['family'],candidate_component_id=components[j],
                candidate_source_sha256=c['source']['source_sha256'],pair_tokens=tokens,
                mining_kind='cross_topic_easy_proposal_not_reviewed',train_admitted=False))
    uses=Counter(n['candidate_unit_id'] for n in negatives)
    if len(uses)!=50 or set(uses.values())!={2}:raise ValueError('negative_diversity_not50_units_reused_twice')
    summary=dict(gate='AUTHORED_50_INDEPENDENT_LABEL_REVIEW_PENDING',questions=50,positive_pairs=50,negative_proposals=100,
        unique_negative_units=50,max_negative_reuse=2,max_positive_tokens=max(q['positive_pair_tokens'] for q in questions),
        max_negative_tokens=max(n['pair_tokens'] for n in negatives),provider_calls=0,train_admissions=0)
    write_stage(ROOT/'reports/missing12-next50-label-proposal-v1',{'questions.jsonl':questions,'negative-proposals.jsonl':negatives,
        'preflight.json':pf,'summary.json':summary},schema='missing12-authorized-question-and-label-proposal-v1',
        inputs=[base/'05-allocation/manifest.json',ROOT/'reports/missing12-atomic-candidates-v1/manifest.json',tok_path,Path(__file__)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
