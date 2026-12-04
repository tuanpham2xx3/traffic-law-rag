"""Individually authored, source-relative TEST questions from frozen slots only."""
import json
import re
from collections import Counter
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, sha_bytes, write_stage
from tools.data.train432_normalize_metadata import digest

SOURCE = ROOT/'reports/train432-pretrain-v3/04-frozen-evaluation-final/evaluation-slots.jsonl'
OUTPUT = ROOT/'reports/train432-pretrain-v3/05-test-authoring'
# Each line is a consciously authored question, indexed by frozen TEST order.
QUESTIONS = '''Cơ sở dữ liệu về trật tự, an toàn giao thông đường bộ được quản lý tập trung ở đâu, và UBND cấp tỉnh chịu trách nhiệm gì trong phạm vi thẩm quyền?
Bộ nào chủ trì quản lý nhà nước về thương mại điện tử trong vận tải, và có nhiệm vụ thanh tra, xử lý vi phạm lĩnh vực này không?
Cơ sở đăng kiểm dự kiến nghỉ liên tục 10 ngày phải gửi văn bản cho những cơ quan nào, nêu những gì và có phải thông báo tại phòng chờ không?
Tôi lái ô tô vận chuyển động vật sống thuộc loại phải có giấy tờ nhưng không mang đủ. Khung phạt tiền là bao nhiêu?
Quyển IDP có kích thước, màu bìa và màu trang bên trong như thế nào, có ký hiệu bảo mật không?
Người học bồi dưỡng kiến thức pháp luật giao thông đường bộ phải học ở đâu và tổng chương trình có bao nhiêu giờ?
Các xã ngoại thành Hà Nội có thuộc khu vực I không, và đặc khu trực thuộc cấp tỉnh tại khu vực I được xếp vào khu vực nào?
Trước buổi tuần tra, Tổ viên Cảnh sát giao thông cần nắm những nội dung gì và chuẩn bị theo phân công của ai?
UBND tỉnh có trách nhiệm quản lý nhà nước đối với cơ sở dữ liệu trật tự, an toàn giao thông đường bộ trong giới hạn nào?
Thanh tra, kiểm tra và xử lý vi phạm thương mại điện tử trong vận tải đường bộ là nhiệm vụ của bộ nào?
Cơ sở đăng kiểm ngừng hoạt động liên tục 7 ngày phải thông báo tại đâu và có phải duy trì bộ phận xử lý hồ sơ kiểm định không?
Người lái ô tô vận chuyển thực phẩm tươi sống không chấp hành quy định an toàn thực phẩm, vệ sinh dịch tễ, phòng dịch và vệ sinh môi trường bị phạt tiền và trừ bao nhiêu điểm GPLX?
Số IDP gồm ký hiệu quốc gia nào và phần số phía sau lấy từ đâu, có bao nhiêu chữ số?
Tổng thời gian chương trình bồi dưỡng kiến thức pháp luật về giao thông đường bộ là mấy giờ?
Việc đổi, cấp lại chứng nhận đăng ký và biển số xe có được xếp trong nhóm đổi chứng nhận đăng ký xe và biển số xe cơ giới không?
Tổ trưởng phải phổ biến, kiểm tra những gì trước khi phát lệnh tuần tra; đơn vị đã có App VNeCSGT phát lệnh ở đâu?
Các bộ và cơ quan thuộc Chính phủ phối hợp với cơ quan nào để xây dựng, quản lý cơ sở dữ liệu trật tự, an toàn giao thông đường bộ?
Nếu cơ sở đăng kiểm ngừng hoạt động liên tục 6 tháng thì phải gửi thông báo cho ai, nêu gì và báo trước bao lâu?
Với người lái ô tô vi phạm quy định vận chuyển thực phẩm tươi sống tại khoản 2 Điều 24, ngoài xử phạt còn bị trừ mấy điểm GPLX?
Trong IDP, trang 4 có nội dung gì, còn phần khai về người lái xe và phân hạng ở trang 5 và trang 6 dùng ngôn ngữ nào?
Cơ sở đào tạo người điều khiển xe máy chuyên dùng thực hiện bồi dưỡng, kiểm tra, cấp chứng chỉ cần những điều kiện cơ sở vật chất nào?
Xe đã đăng ký tại Việt Nam, không thuộc sang tên, di chuyển hay đổi, cấp lại theo điểm a, b khoản 4 Điều 4, được cấp chứng nhận và biển số thì thuộc nhóm dịch vụ nào?
Khi kiểm soát, CSGT phải chào và ứng xử ra sao; những tình huống nào được loại trừ việc chào theo Điều lệnh?
Cơ sở đăng kiểm ngừng liên tục 15 ngày có được bỏ hẳn bộ phận giải quyết công việc liên quan hồ sơ kiểm định không?
Cá nhân, tổ chức vi phạm khoản 1 hoặc khoản 2 Điều 31 về biển số, sản xuất hoặc lắp ráp trái phép còn bị tịch thu những gì?
Dữ liệu sát hạch tại trung tâm sát hạch phải lưu tối thiểu bao lâu, và dữ liệu sát hạch, cấp đổi GPLX ở Phòng CSGT có cùng thời hạn đó không?
Nhóm được gọi chung là xe mô tô có bao gồm xe máy điện và mô tô ba bánh không?
Tôi xuất trình giấy tờ đã tích hợp, cập nhật trong tài khoản định danh điện tử hoặc cơ sở dữ liệu Bộ Công an. CSGT kiểm tra theo cách nào?
Nhân sự cơ sở đăng kiểm có thể kiêm nhiệm giữa các bộ phận không và khi nào được tính vào bộ phận kiêm nhiệm?
Ngoài xử phạt, cá nhân hoặc tổ chức vi phạm khoản 1, khoản 2 Điều 31 có phải nộp lại lợi bất hợp pháp không?
Dữ liệu sát hạch, cấp, đổi, cấp lại và thu hồi GPLX ở Phòng CSGT phải lưu tối thiểu bao nhiêu năm?
Khu vực II gồm những địa bàn nào, đặc khu trực thuộc cấp tỉnh nằm trong khu vực I có thuộc khu vực II không?
Kiểm soát xe chở người từ 9 chỗ trở lên, không kể người lái, hoặc xe có kích thước tương đương thì CSGT có phải lên khoang chở người không?
Bộ phận kiểm định của cơ sở đăng kiểm gồm những người nào và làm nhiệm vụ gì?
Một cá nhân và một tổ chức mua bán biển số không do cơ quan có thẩm quyền sản xuất hoặc cho phép thì mỗi bên chịu khung tiền phạt nào?
Dữ liệu sát hạch, cấp, đổi, cấp lại, thu hồi GPLX tại Cục CSGT có thời gian lưu trữ tối đa bao nhiêu năm?
Xe cũ đã đăng ký ở nước ngoài, nay đăng ký lần đầu tại Việt Nam, có thuộc khái niệm cấp mới chứng nhận đăng ký và biển số xe không?
Nếu chủ xe đưa bản giấy các giấy tờ thì CSGT chỉ xem giấy hay còn phải tra cứu cơ sở dữ liệu?
Bộ phận văn phòng cơ sở đăng kiểm gồm ai và hỗ trợ công việc gì?
Sản xuất biển số trái phép hoặc sản xuất, lắp ráp trái phép phương tiện cơ giới đường bộ thì cá nhân và tổ chức bị phạt trong khoảng nào?
Đăng ký sang tên, di chuyển xe được xếp trong nhóm cấp mới hay nhóm đổi chứng nhận đăng ký xe và biển số xe cơ giới?
Kết thúc kiểm soát, CSGT phải báo cáo ai và thông báo cho người điều khiển, người liên quan những nội dung nào?
Ai thuộc bộ phận lãnh đạo cơ sở đăng kiểm và họ có nhiệm vụ gì?
Người điều khiển xe cơ giới biển số nước ngoài hoạt động vượt phạm vi, tuyến hoặc đoạn đường được phép bị phạt bao nhiêu tiền?
Trong cách gọi chung là xe ô tô, có gồm rơ moóc, sơ mi rơ moóc và xe chở hàng bốn bánh có động cơ không?
Xe đã dừng đúng chỗ để kiểm soát, CSGT trước hết đề nghị người điều khiển thực hiện những việc gì?
Người lái xe cơ giới biển số nước ngoài vào giao thông tại Việt Nam, thuộc loại phải được chấp thuận hoặc cấp phép nhưng không có văn bản đó, chịu khung phạt nào?
Xe của lực lượng công an dùng cho an ninh, đăng ký tại Cục CSGT, áp dụng mức lệ phí khu vực nào?
Tôi muốn xem ảnh vi phạm do thiết bị nghiệp vụ ghi nhận; Tổ CSGT cho xem ở đâu nếu tại chỗ chưa có ảnh?
Người điều khiển xe chở khách gắn biển số nước ngoài không có danh sách hành khách theo quy định bị phạt bao nhiêu?
Lệ phí đăng ký, cấp biển số căn cứ nơi cư trú hay nơi cấp biển; riêng người trúng đấu giá biển số thì căn cứ khu vực nào?
Kết quả thiết bị kỹ thuật nghiệp vụ ghi nhận vi phạm có thể ở dạng nào và phải được thống kê, lưu trữ thế nào?
Người lái xe cơ giới biển số nước ngoài vận chuyển hành khách, hàng hóa trái điều ước quốc tế, ngoài các trường hợp loại trừ ở khoản 1, 4, 5, 6 Điều 37, bị phạt mức nào?
Giá xe mô tô để tính bậc lệ phí đăng ký, cấp biển số là giá mua hay giá tính lệ phí trước bạ tại thời điểm nào?
CSGT được dùng thiết bị nghiệp vụ để thu thập vi phạm gì và người điều khiển phương tiện có nghĩa vụ hợp tác không?
Người lái xe cơ giới biển số nước ngoài thuộc diện phải gắn biển tạm nhưng không gắn, hoặc gắn biển tạm không do cơ quan có thẩm quyền cấp, bị phạt bao nhiêu?
Cơ quan đại diện ngoại giao, cơ quan lãnh sự và đại diện tổ chức quốc tế thuộc Liên hợp quốc có được miễn lệ phí đăng ký, cấp biển số không?
Giải quyết xong từng vụ việc, khi nào phải ghi vào sổ kế hoạch và nhật ký tuần tra, cách ghi cần thế nào?
Người điều khiển phương tiện cơ giới biển số nước ngoài không gắn ký hiệu phân biệt quốc gia theo quy định bị phạt tiền trong khoảng nào?
Đối tượng ngoại giao, lãnh sự và gia đình thuộc khoản 2 Điều 6 cần đáp ứng điều kiện gì để miễn lệ phí, khi đăng ký phải xuất trình giấy tờ nào?
Với vụ vi phạm, sổ kế hoạch và nhật ký tuần tra phải ghi những nội dung về người, xe, vi phạm và biện pháp xử lý nào?
Lái xe cơ giới gắn biển số nước ngoài lưu hành trên lãnh thổ Việt Nam quá thời hạn quy định thì chịu khung tiền phạt nào?
Tổ chức nước ngoài không thuộc nhóm ngoại giao, lãnh sự ở khoản 1, 2 nhưng được miễn theo cam kết quốc tế cần đưa tài liệu gì cho cơ quan đăng ký?
Đơn vị CSGT đã được trang bị App VNeCSGT thì ghi nhật ký tuần tra, kiểm soát bằng cách nào?
Người lái phương tiện cơ giới biển số nước ngoài không có bản dịch tiếng Anh hoặc tiếng Việt của giấy tờ phương tiện theo quy định bị phạt bao nhiêu?
Xe mô tô ba bánh chuyên dùng cho người khuyết tật có được miễn lệ phí đăng ký, cấp biển số không?
Tai nạn, ùn tắc giao thông, hoạt động tội phạm và vụ việc khác cần được ghi trong nhật ký tuần tra những nội dung nào?
Người lái ô tô biển số nước ngoài có tay lái bên phải không đi theo đoàn, không có hỗ trợ, hướng dẫn giao thông theo quy định chịu mức phạt nào?
Cấp mới đăng ký và biển số xe mô tô trị giá trên 15 triệu đến 40 triệu đồng: khu vực I và II mỗi nơi thu bao nhiêu đồng một lần một xe?
Kết thúc ca tuần tra, Tổ trưởng có trách nhiệm báo cáo nội dung gì?
Người điều khiển xe cơ giới biển số nước ngoài vi phạm những khoản, điểm nào của Điều 37 thì bị buộc tái xuất phương tiện khỏi Việt Nam?
Chỉ cấp đổi biển số cho xe ô tô thì lệ phí ở khu vực I và khu vực II là bao nhiêu đồng mỗi lần mỗi xe?
Kết thúc tuần tra, Tổ trưởng tổ chức họp rút kinh nghiệm, ghi nhật ký và ký xác nhận những nội dung gì?
Người lái xe cơ giới biển số nước ngoài không có giấy phép liên vận, giấy phép vận tải đường bộ quốc tế, hoặc giấy đã hết hạn, bị phạt bao nhiêu?
Cấp đổi chứng nhận đăng ký kèm biển số xe ô tô thu bao nhiêu đồng mỗi lần mỗi xe tại khu vực I và II?
Đơn vị CSGT phối hợp khai thác camera của tổ chức quản lý hạ tầng, vận tải nhằm những mục đích nào?
Cấp mới đăng ký, biển số ô tô chở người từ 9 chỗ trở xuống, gồm xe con pick-up, thu bao nhiêu đồng mỗi lần mỗi xe ở khu vực I và II?
Khi tiếp xúc với Nhân dân và người vi phạm, cán bộ CSGT phải giữ lễ tiết, tác phong và thái độ ứng xử thế nào?
Cấp đổi giấy đăng ký kèm biển số xe mô tô thì lệ phí khu vực I và II là bao nhiêu đồng một lần một xe?
Lực lượng khác trong Công an nhân dân được cấp trang bị để tuần tra thì khi hết nhiệm vụ phải bàn giao và ký nhận ra sao?
Đăng ký tạm thời cùng biển số tạm thời bằng kim loại thu bao nhiêu đồng mỗi lần mỗi xe tại hai khu vực?
Phiếu gửi thông báo vi phạm hành chính hoặc thông báo dữ liệu phản ánh vi phạm giao thông dùng mẫu số mấy?
Chỉ cấp đổi biển số xe mô tô thì mỗi lần mỗi xe phải nộp bao nhiêu đồng ở khu vực I và II?
Thông báo dữ liệu gồm thông tin, hình ảnh phản ánh vi phạm trật tự, an toàn giao thông đường bộ dùng mẫu nào?
Cấp đổi giấy đăng ký không kèm biển số xe thì mức thu mỗi lần mỗi xe ở khu vực I và II là bao nhiêu đồng?
CSGT kiểm soát những giấy tờ nào liên quan người và xe; bản sao đăng ký có chứng thực phải kèm giấy tờ gì của ngân hàng?
Đăng ký xe tạm thời và biển số tạm thời bằng giấy có mức lệ phí bao nhiêu đồng mỗi lần mỗi xe tại khu vực I, II?
Khi kiểm soát an toàn vận tải đường bộ, CSGT kiểm tra những đặc tính nào của hàng hóa và số người chở trên xe?
Rơ moóc, sơ mi rơ moóc đăng ký rời được cấp mới đăng ký, biển số: hai khu vực thu bao nhiêu đồng một lần một xe?
Giấy tờ đã tích hợp và cập nhật trên tài khoản định danh điện tử hoặc cơ sở dữ liệu Bộ Công an thì kiểm tra điện tử có giá trị như xem giấy trực tiếp không?
Cấp mới đăng ký, biển số ô tô không thuộc nhóm ô tô chở người từ 9 chỗ trở xuống gồm xe con pick-up và không phải rơ moóc, sơ mi rơ moóc đăng ký rời, thu bao nhiêu đồng mỗi lần mỗi xe ở khu vực I và II?
CSGT kiểm soát điều kiện của phương tiện theo trình tự nào và kiểm tra những hạng mục gì?
Cấp mới đăng ký, biển số xe mô tô trị giá không quá 15 triệu đồng thu bao nhiêu đồng mỗi lần mỗi xe ở khu vực I và II?
Chữ và phù hiệu trên xe chuyên dùng CSGT được bố trí ở đâu, kích thước chữ và quan hệ kích thước giữa hai dòng chữ thế nào?
Xe mô tô trị giá trên 40 triệu đồng khi cấp mới đăng ký, biển số phải nộp bao nhiêu đồng mỗi lần mỗi xe tại khu vực I và II?
CSGT được sử dụng đèn ưu tiên liên tục trong những trường hợp tuần tra, kiểm soát nào?
Ô tô tuần tra, kiểm soát CSGT phải có vạch sơn và các dòng chữ, phù hiệu ở đâu, màu sắc và kích thước ra sao?
Vũ khí, công cụ hỗ trợ của CSGT khi tuần tra, kiểm soát gồm những loại nào?
CSGT tuần tra công khai mặc trang phục gì; kiểm soát ban đêm hoặc khi sương mù hạn chế tầm nhìn phải mặc thêm gì?
Phương tiện, thiết bị thông tin liên lạc của CSGT gồm gì và phần mềm nghiệp vụ trên thiết bị di động được gọi tắt là gì?'''.splitlines()

# Secondary scopes are already allocated TEST primaries, never new slots.
SECONDARY = {1:9, 2:10, 3:11, 6:14, 7:32, 11:24, 12:19, 26:31}
QUESTIONS[35]='Hỏi tiếp về dữ liệu GPLX, nhưng lần này là tại Cục CSGT: dữ liệu sát hạch, cấp, đổi, cấp lại và thu hồi được lưu tối đa bao nhiêu năm?'
QUESTIONS[53]='Mình tính lệ phí đăng ký, cấp biển xe mô tô thì lấy giá mua xe hay giá tính lệ phí trước bạ, và lấy ở thời điểm nào?'
QUESTIONS[63]='Còn chuyện ghi nhật ký tuần tra ở đơn vị đã được trang bị App VNeCSGT thì làm trên đâu?'

def main():
    slots=[s for s in load_jsonl(SOURCE) if s['split']=='test']
    assert len(slots)==len(QUESTIONS)==100
    tok=Tokenizer.from_file(str(ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'))
    tok.no_truncation();tok.no_padding()
    rows=[]
    for number,(slot,question) in enumerate(zip(slots,QUESTIONS),1):
        selected=[slot]+([slots[SECONDARY[number]-1]] if number in SECONDARY else [])
        evidence=[]; facts=[]
        for scope in selected:
            witnesses=[]
            for witness in scope.get('parent_witnesses',[]):
                text=normalized(witness['raw_quote'])
                if text and text!=normalized(scope['raw_quote']) and not text.startswith(normalized(scope['raw_quote'])):
                    witnesses.append(witness)
            # A table needs heading, units, column names; referenced I.2/I.3 exclusions
            # are explicit secondary source context, without importing external laws.
            if scope['fact_quote'].startswith('| I.1 |'):
                for other in slots:
                    if other['fact_quote'].startswith(('| I.2 |','| I.3 |')):
                        witnesses.append({'raw_quote':other['raw_quote'],'role':'vehicle_exclusion_context'})
            texts=list(dict.fromkeys(normalized(w['raw_quote']) for w in witnesses))
            texts.append(normalized(scope['raw_quote']))
            passage='\n'.join(texts)
            evidence.append({'scope_id':scope['scope_id'],'visible_passage':passage,'visible_passage_sha256':sha_bytes(passage.encode()),'source_sha256':scope['source_sha256'],'source_md':scope['source_md'],'quote_sha256':scope['quote_sha256'],'context_witnesses':witnesses})
            facts.append({'fact':scope['fact_quote'],'quote':scope['raw_quote'],'scope_id':scope['scope_id']})
        answer=' '.join(s['fact_quote'] for s in selected)
        # Parent bindings are material to the answer, not merely metadata.
        if slot['instrument_id']=='ND-168-2024':
            answer='Người điều khiển phương tiện cơ giới đường bộ gắn biển số nước ngoài: '+answer if slot['article']=='37' else answer
            if slot.get('point'):
                clause=next((normalized(w['raw_quote']) for w in slot['parent_witnesses'] if normalized(w['raw_quote']).startswith(str(slot['clause'])+'. ')), '')
                answer=clause+' '+answer
        if slot['instrument_id']=='TT-155-2025-BTC' and slot['fact_quote'].startswith('|'):
            parts=slot['fact_quote'].split('|')
            answer=f'{parts[2].strip()}: khu vực I {parts[3].strip()} đồng/lần/xe; khu vực II {parts[4].strip()} đồng/lần/xe.'
        row={'id':f'v3-test-{number:03d}','primary_scope_id':slot['scope_id'],'scope_digest':digest(slot),'split':'test','query':question,'version_scope':'source_relative','source_edition':slot['instrument_id'],'expected_answer':answer,'required_facts':facts,'evidence_scope_ids':[s['scope_id'] for s in selected],'style': 'multi_claim' if number in SECONDARY else ('scenario' if number in (4,18,24,28,35,37,38,47,49,50,56,59,62,65,68,74) else 'direct'),'source_relative_only':True,'current_law_certified':False,'review_status':'PENDING','evidence':evidence}
        if number in (36,64):row['style']='resolved_followup'
        if number==54:row['style']='colloquial'
        for ev in evidence:
            ev['pair_tokens']=len(tok.encode(question,ev['visible_passage']).ids)
        rows.append(row)
    violations=[{'id':r['id'],'scope_id':e['scope_id'],'tokens':e['pair_tokens']} for r in rows for e in r['evidence'] if e['pair_tokens']>384]
    if violations:
        raise ValueError(violations)
    summary={'questions':len(rows),'primary_scopes':len(set(r['primary_scope_id'] for r in rows)),'multi_claim_questions':len(SECONDARY),'styles':dict(Counter(r['style'] for r in rows)),'pair_tokens_max':max(e['pair_tokens'] for r in rows for e in r['evidence']),'provider_calls':0,'training_authorized':False,'review_status':'PENDING_INDEPENDENT_REVIEW'}
    write_stage(OUTPUT,{'questions.jsonl':rows,'summary.json':summary},schema='train432-v3-test-authoring-v1',inputs=[SOURCE,ROOT/'tools/data/author_train432_test100.py'],passed=False)
    print(json.dumps(summary,ensure_ascii=False))

if __name__=='__main__':main()
