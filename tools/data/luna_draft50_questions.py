"""Create Luna's source-bound draft questions for the frozen 50-slot job."""
import json
from tools.data.all33_authoring_fact_seeds import ROOT, load_jsonl, sha_bytes

QUESTIONS = [
    'Người thuộc trường hợp khoản 2 Điều 6 khi đăng ký xe cần xuất trình giấy tờ nào để được miễn lệ phí?',
    'Mức hỗ trợ cho người cung cấp thông tin về một vụ vi phạm tối đa được tính thế nào?',
    'Nếu làm hệ thống thoát nước đường bộ qua bất động sản khác gây thiệt hại, ai phải bồi thường?',
    'Sổ giấy phép lái xe quốc tế IDP có kích thước bao nhiêu?',
    'Tổ hợp đầu kéo kéo sơ mi rơ moóc từ sáu trục, khoảng cách 3,2–4,5 m được chở tối đa bao nhiêu; chở một công te nơ thì sao?',
    'Học sinh tập lái xe gắn máy theo bốn hình mẫu nào?',
    'Trong một vụ tai nạn, giới hạn bồi thường thiệt hại tài sản do ô tô, máy kéo hoặc rơ moóc được kéo gây ra là bao nhiêu?',
    'Tiền bán hồ sơ đấu giá một biển số ô tô và một biển số mô tô, xe gắn máy lần lượt là bao nhiêu?',
    'Thời gian nào được tính là học lái xe ban đêm?',
    'Xe chở hàng bốn bánh dùng động cơ điện có công suất tối đa bao nhiêu kilowatt theo định nghĩa trong luật?',
    'Taxi tải trong quy định này dùng ô tô có trọng tải tối đa bao nhiêu?',
    'Cơ sở đăng kiểm có từ ba dây chuyền trở lên phải tăng thêm bao nhiêu diện tích cho mỗi dây chuyền từ dây chuyền thứ ba?',
    'Những cơ quan, tổ chức quốc tế nào thuộc nhóm được miễn lệ phí đăng ký xe theo khoản 1 Điều 6?',
    'Giá tối đa và giá cụ thể dịch vụ kiểm định xe có tính cả thiết bị xếp dỡ, thiết bị áp lực lắp trên xe không?',
    'Khoản chi khen thưởng tập thể, cá nhân có thành tích bảo đảm an toàn giao thông thuộc nội dung chi của cơ quan nào?',
    'Tỷ lệ đất dành cho giao thông trên đất xây dựng đô thị nằm trong khoảng nào?',
    'Cơ quan nào ban hành quyết định tổ chức kỳ sát hạch lái xe theo quy trình này?',
    '“Đơn nguyên hàng” được hiểu gồm những loại kiện hàng hoặc cấu kiện nào?',
    'Giáo dục giao thông cho học sinh tiểu học tập trung vào nội dung gì?',
    'Giới hạn trách nhiệm bảo hiểm cho thiệt hại tài sản do mô tô, xe gắn máy gây ra là bao nhiêu trong một vụ tai nạn?',
    'Tiền trúng đấu giá biển số xe là khoản tiền nào?',
    'Thiết bị DAT trên xe ô tô tập lái truyền dữ liệu về máy chủ nào?',
    'Người có giấy phép lái xe hạng D2 được lái ô tô chở tối đa bao nhiêu chỗ, không tính ghế lái?',
    'Xe bốn bánh có gắn động cơ kinh doanh vận tải hành khách được sử dụng tối đa bao nhiêu năm?',
    'Cơ sở đăng kiểm phải gửi danh sách xe hết niên hạn của năm trước trước ngày nào và đến những cơ quan nào?',
    'Thông tư 155 không áp dụng cho những trường hợp đăng ký xe chuyên dùng hoặc xe quân đội nào?',
    'Nếu ô tô chở người cùng khoảng cách trục nhưng có nhiều kiểu số chỗ được chứng nhận, áp dụng giá kiểm định theo kiểu nào?',
    'Tờ khai hàng hóa ký gửi phải lập thành bao nhiêu bản và mỗi bên giữ mấy bản?',
    'Hồ sơ dự sát hạch các hạng giấy phép được liệt kê cần chứng chỉ hoặc xác nhận đào tạo nào?',
    'Tổ hợp đầu kéo từ sáu trục, khoảng cách lớn hơn 4,5 m đến 6,5 m được phép có khối lượng toàn bộ tối đa bao nhiêu?',
    'Xe cơ giới có niên hạn sử dụng dưới một năm áp dụng thời hạn bảo hiểm bắt buộc như thế nào?',
    'Chi phí đấu giá trả cho tổ chức hành nghề đấu giá là bao nhiêu trên mỗi biển số ô tô và mô tô?',
    'Dữ liệu quản lý DAT được truyền từ đâu đến máy chủ của cơ quan nào?',
    'Người trúng đấu giá có bao lâu để đăng ký gắn biển và được kéo dài tối đa bao lâu nếu có trở ngại khách quan?',
    'Xe bốn bánh kinh doanh vận tải hàng hóa phải dán phù hiệu nào và ở vị trí nào trên kính?',
    'Cơ sở đăng kiểm bị thu hồi giấy chứng nhận khi số lượt đăng kiểm viên bị tạm đình chỉ hoặc bị thu hồi chứng chỉ đạt ngưỡng nào trong 12 tháng?',
    'Thông tư 40 áp dụng cho những dịch vụ kiểm định loại xe nào, và loại trừ xe gì?',
    'Khoản chi địa phương nào được áp dụng cho lực lượng trực tiếp bảo đảm an toàn giao thông làm ban đêm hoặc thêm giờ?',
    'Đường bộ đang khai thác nhưng không đáp ứng cấp kỹ thuật, thời hạn hoặc lưu lượng cần được xử lý theo hướng nào?',
    'Tổ hợp đầu kéo năm trục, khoảng cách 3,2–4,5 m được phép có khối lượng toàn bộ tối đa bao nhiêu?',
    'Tổ chức đấu giá được bán và nhận hồ sơ tham gia đến thời điểm nào trước ngày mở cuộc đấu giá?',
    'Người lái ô tô kinh doanh vận tải và vận tải nội bộ được lái liên tục tối đa bao lâu?',
    'Xe bốn bánh kinh doanh vận tải hành khách phải dán phù hiệu nào và ở vị trí nào?',
    'Dây chuyền kiểm định loại II kiểm tra được xe có khối lượng phân bố lên mỗi trục đơn tối đa bao nhiêu?',
    'Khi đất bảo vệ đường bộ chồng lấn hành lang đê hoặc công trình thủy lợi, việc sử dụng đất phải bảo đảm điều gì?',
    'Kỳ sát hạch lái xe ô tô phải có tối thiểu bao nhiêu người giám sát?',
    'Cụm trục kép cách nhau từ 1,0 m đến dưới 1,3 m chịu tải trọng tối đa bao nhiêu?',
    'Giấy phép lái xe hạng D1 áp dụng cho ô tô chở bao nhiêu người, không kể người lái?',
    'Những loại xe kinh doanh vận tải hàng hóa nào phải có phù hiệu XE TẢI, và phù hiệu dán ở đâu?',
    'Khi phát hiện công trình đường bộ hư hỏng, bị xâm hại hoặc hành lang bị lấn chiếm, người phát hiện cần báo cho ai?',
]


def main():
    release = ROOT / 'reports/all33-luna-draft50-release-v1'
    seeds = load_jsonl(release / 'fact-seeds.jsonl')
    jobs = {r['slot_id']: r for r in load_jsonl(release / 'worker-job.jsonl')}
    if len(QUESTIONS) != 50 or len(seeds) != 50:
        raise ValueError('expected_exactly_50')
    output = []
    for seed, question in zip(seeds, QUESTIONS):
        job = jobs[seed['slot_id']]
        output.append({'slot_id': seed['slot_id'], 'seed_sha256': job['seed_sha256'],
                       'question': question, 'expected_answer': seed['required_facts'][0]['fact']})
    out = ROOT / 'reports/luna-draft50-output-v2'
    out.mkdir(parents=True, exist_ok=False)
    data = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in output).encode('utf-8')
    (out / 'questions.jsonl').write_bytes(data)
    report = {'producer': 'GPT-6 Luna', 'draft_questions': len(output), 'train_admitted': False,
              'semantic_review': 'required', 'sha256': sha_bytes(data),
              'source_release': 'reports/all33-luna-draft50-release-v1'}
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
