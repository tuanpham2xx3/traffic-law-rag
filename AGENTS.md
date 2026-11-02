## graphify

- Khi audit thấy dòng dẫn chiếu như “Điều42, Điều43…” bị nhận thành heading, phải kiểm canonical article/source-group/split và các mẫu đã dùng chunk đó; không chỉ sửa nhãn câu mới. Không khẳng định lỗi OCR nội dung nếu lỗi được xác minh là cấu trúc parser. Giữ edition cũ bất biến, tạo mapping/revision mới và rejudge dữ liệu ảnh hưởng trước khi bỏ khóa nguồn. Thiếu group không tự chứng minh heldout leakage: phải đối chiếu cả Gold-blocked registry.
- Khi sửa nguồn làm một mẫu chuyển về family Gold/heldout, phải loại mẫu đó khỏi TRAIN dù quote vẫn đúng hoặc có thể tách nhiều positive. Bằng chứng xung đột family trong dataset không tự chứng minh model production đã được train bằng mẫu đó; phải kiểm lineage training riêng trước khi kết luận contamination của model. Không tái sử dụng tên/nhãn Điều cũ để giữ eligibility.

## Ghi nhớ trao đổi và thông báo sớm

- Question batch next50 (2026-11-01): packet phải kiểm cả schema `required_fact` dạng đơn và `required_facts` dạng danh sách; thiếu facts là lỗi packet, không phải câu không có yêu cầu. Dừng gán nhãn và tạo revision packet mới. Negative thiếu một phần danh sách/điều kiện vẫn là partial nếu hỗ trợ bất kỳ thành phần đáp án nào. Kiểm chỉ số fact 0-based và dedup nội dung passage, không chỉ chunk ID; đoạn cùng nội dung khác số mục chỉ tính một negative. Giữ raw/review cũ và ghi rõ mọi chuẩn hóa trong derivative.
- Question batch next50 source gate (2026-11-01): candidate pool admission booleans không thay exact split witness row. Khi witness thiếu hoặc không khớp, không cho vào positive/negative dù `exact_split_admission.train_admitted` báo true. Chọn lại từ ứng viên đã có review `none`, pin chính xác source/split/hash, giữ lần assemble sai dưới disposition `INVALIDATED_DO_NOT_USE`; không ghi đè hoặc giữ nhãn PASS.

- Review amendment closure (2026-10-29): người dùng chỉ muốn duyệt các risk cao.
  Agent tự xử lý các mục thấp/trung bình bằng Gemini/9router và kiểm chứng nguồn;
  không đẩy toàn bộ warning vào hàng chờ thủ công. Mâu thuẫn số liệu, phạm vi,
  dẫn chiếu/hiệu lực hoặc bảng không xác minh được phải giữ blocked và gom riêng.
  Chấp thuận review không biến mâu thuẫn nguồn thành một sửa luật được xác minh.
- HTML nghiệm thu phải có ba phần OCR, TVPL và PDF gốc nhúng ngay trong mục.
  Không gắn nhãn điều khoản sửa đổi hay text trích PDF là TVPL/OCR nếu không
  đúng nguồn. Thiếu TVPL hoặc chưa căn chỉnh thì ghi rõ; vị trí PDF ứng viên
  không được gọi là trang điều khoản đã xác minh. Giữ lựa chọn duyệt qua bản UI mới.
- UI đối chiếu chỉ hiện trích đoạn khác nội dung, tô phần khác; toàn đoạn thu gọn.
  Khác xuống dòng/whitespace/hoá-hóa/ngoặc kép trang trí không phải lỗi nội dung.
  Cảnh báo logic dẫn chiếu trong nguồn phải tách rõ khỏi chênh lệch OCR–TVPL.
  Chưa căn chỉnh cùng phạm vi thì ghi chưa so sánh, không coi toàn đoạn là lỗi.
- Người dùng chốt: agent tự quyết lỗi chữ cơ bản có ngữ cảnh rõ; d/đ trong
  ký hiệu điểm/khoản phải giữ nguyên cặp đối chiếu cho người dùng kiểm thủ công.
  Không dùng sửa chính tả chung để đổi ký hiệu dẫn chiếu, số, đơn vị, phủ định.
- Cập nhật phạm vi nghiệm thu: chỉ đưa d/đ trong ký hiệu pháp lý cho người dùng
  ở một trang riêng. Agent tự duyệt/ghi disposition toàn bộ mục còn lại, kể cả
  giữ nguyên và khóa khi chưa đủ chứng cứ; không chuyển chúng lại thành việc
  người dùng phải duyệt. Giữ khóa không đồng nghĩa dữ liệu đã được sửa/clean.
- Người dùng đã chốt điểm d tại NĐ151 Điều12 khoản8 và duyệt pass toàn bộ phụ
  lục trong lượt nghiệm thu này. Không hỏi/đưa lại hàng chờ đó. Lưu approval
  nguồn user, tách khỏi chứng nhận fidelity bằng máy hay hiệu lực pháp luật;
  agent tiếp tục chịu trách nhiệm các quyết định khác và downstream provenance.

- TVPL browser: người dùng yêu cầu giữ profile cố định để tự đăng nhập/xác minh.
  Dùng profile dự án ngoài repo tại LOCALAPPDATA/GP/tvpl-browser-profile-v1;
  không tự đóng cửa sổ đang chờ đăng nhập, không tạo profile tạm thay phiên đã
  xác minh, không đưa cookies/token/profile vào Git hoặc báo cáo.

- TVPL HTML→text: không dùng `BeautifulSoup.get_text()` với separator trên toàn
  cây DOM vì separator sẽ bị chèn giữa các text node nội tuyến và làm vỡ từ
  tiếng Việt. Chọn đúng legal body trước, rồi serialize block-aware: nối text
  node nội tuyến, chỉ ngắt ở phần tử khối và giữ ranh giới hàng/cột bảng. Luôn
  giữ raw HTML/hash, tạo revision mới, và kiểm toàn corpus rằng ngoài whitespace
  cùng ký hiệu cột do serializer thêm thì nội dung không đổi.
- TVPL OCR cross-check: người dùng chấp nhận dùng text TVPL làm căn cứ đối
  chiếu và đề xuất sửa OCR. Ghi rõ nguồn TVPL và edition; không bắt mọi sửa
  chính tả phải có thêm official quote. Khác biệt edition/số liệu/điều khoản,
  bảng chưa rõ vẫn cần xác minh; việc này không tự chứng nhận hiệu lực hiện hành.
- Khi xuất diff OCR–TVPL, tự lọc khác biệt hình thức như hoá/hóa, khoảng trắng
  tách chữ và dấu chấm/ngoặc kép trang trí. Giữ raw diff để truy vết; không đẩy
  chúng vào hàng chờ người dùng. Không lọc thay đổi số, toán tử, đơn vị hoặc
  từ phủ định bằng cách xóa hết dấu/khoảng trắng một cách mù quáng.
- Quyết định nguồn NĐ236 (2026-10-30): khi PDF chính thức và snapshot TVPL
  cùng ghi một dẫn chiếu thì giữ nguyên đúng văn bản, không tự sửa theo suy
  luận về chủ đề điều khoản. Nghi vấn nội tại không được một mình khóa nguồn
  hoặc bị gọi là lỗi OCR; vẫn phải tách riêng việc xác minh hiệu lực hiện hành.

- OCR intake: người dùng yêu cầu loại hết ký tự rác và kiểm lỗi Điều/khoản/số liệu/bảng trước khi giao HTML đối chiếu PDF–text để duyệt. Không xóa nội dung pháp luật chỉ để hết warning; trang chưa xác minh phải giữ blocked. Không gọi bản OCR thô là sạch 100%, và không ghi model review vào frontmatter nếu chưa thực sự review. Chỉ promote edition sau duyệt thủ công theo yêu cầu này.
- Trang OCR/draft rỗng phải đối chiếu ảnh PDF trước khi ghi là trang trắng; đặc biệt kiểm chữ xoay ngang, trang bìa phụ lục và bảng. Verdict clean hoặc thao tác xóa toàn trang của model không chứng minh nguồn không có nội dung. Ghi disposition nguồn/hash/trang thật, khôi phục nội dung mất bằng revision mới.
- Tải PDF từ Công báo: HTTP200 và magic PDF không chứng minh đó là toàn văn
  pháp luật. Endpoint tải có thể trả PDF chụp trang web. Kiểm số/ký hiệu,
  chuỗi Điều, nội dung đầu/cuối và số trang; ưu tiên link tệp đính kèm từ trang
  văn bản. Bản tải nhầm phải giữ disposition bị loại và dùng revision mới.

- Không gọi audit có side effect ghi/export lại manifest của stage đã bị downstream pin. Việc thêm thư mục con có thể làm recursive manifest đổi hash dù nhãn không đổi. Dùng verifier chỉ đọc để dựng lại raw/labels và so hash; nếu cần export mới thì tạo revision riêng. Khi khôi phục artifact bị ghi nhầm, chỉ phục hồi khi bytes dựng lại khớp hash đã pin trước sự cố; giữ bản bị ghi nhầm và provenance, không sửa hash downstream để bỏ gate.

- Sau mỗi lần tổng kết/checkpoint, trước khi gửi báo cáo, tự đánh giá và lưu những ý quan trọng: quyết định đã chốt và lý do, yêu cầu/ràng buộc của người dùng, kết quả kèm bằng chứng, lỗi đã gặp và nguyên nhân được xác minh, bài học tránh tái diễn, blocker và hành động tiếp theo. Không cần chờ người dùng nhắc hoặc xin phép cho việc ghi chú thông thường.
- Ghi quy tắc áp dụng lâu dài vào AGENTS.md; ghi trạng thái, lệnh, artifact, metric và việc tiếp theo vào plan đang dùng hoặc báo cáo liên quan. Ưu tiên cập nhật file hiện có, không tạo nhiều bản ghi trùng lặp hay chép nguyên lịch sử chat. Trước khi lưu, đối chiếu ghi chú cũ và sửa thông tin đã lỗi thời; giữ dấu vết thay đổi quyết định quan trọng.
- Phân biệt rõ điều đã xác minh, giả thuyết và việc chưa kiểm tra. Không biến suy luận hoặc lời tổng kết trước thành sự thật nếu thiếu bằng chứng. Khi tiếp tục, dùng các ghi chú này để kiểm tra quyết định và ngăn lặp lỗi, không chỉ đọc rồi bỏ qua.
- Timeout ở client không chứng minh mọi tài khoản provider đã hết quota. Kiểm log router và thời gian upstream, phân biệt tài khoản bị 429 với tài khoản còn hoạt động; giới hạn retry/budget, thử batch nhỏ hoặc deadline phù hợp. Nếu chuyển sang Codex duyệt, ghi reviewer và provenance thật, không giả response/API usage của Gemini.
- Không coi lịch sử chat là bộ nhớ đầy đủ hoặc bảo đảm tự đọc được ở phiên sau. Khi người dùng chốt yêu cầu, sửa hiểu nhầm hoặc chỉ ra lỗi, cập nhật quy tắc bền vững vào AGENTS.md và kết quả/checkpoint vào plan đang dùng. Không lưu secret, API key hay token vào tài liệu.
- Trước khi tiếp tục công việc, đọc AGENTS.md và plan/checkpoint mới nhất; đối chiếu artifact thực tế, không suy diễn rằng công việc trước đã hoàn thành.
- Báo ngay khi phát hiện dữ liệu sai nhãn, thiếu tập đánh giá, hết budget hoặc gate không đạt: nêu lỗi, phạm vi ảnh hưởng, bước đang bị khóa và hướng xử lý. Không chờ người dùng hỏi, không chỉ báo sau khi đã tiêu tốn thêm tài nguyên. Thông báo không đồng nghĩa tự ngừng: tiếp tục phần việc độc lập đã được phép.
- Dùng thuật ngữ dễ hiểu: candidate là đoạn ứng viên; positive là đoạn hỗ trợ đáp án; negative là đoạn không hỗ trợ đáp án. Phân biệt loại khỏi negative với loại khỏi toàn bộ dữ liệu.

## Hợp đồng dữ liệu reranker — chốt ngày 2026-10-25

- Payload gửi LLM duyệt ngữ nghĩa chỉ chứa query, facts/quotes, đoạn nhìn thấy,
  ngữ cảnh nguồn và ID/hash cần thiết. Token IDs, offsets, sequence IDs giữ trong
  artifact kiểm chứng local; không gửi lặp toàn bộ mảng vào prompt vì làm tăng
  token mà không tăng căn cứ ngữ nghĩa. Đổi payload/prompt phải tạo revision mới,
  giữ raw cũ và cộng dồn budget. Pilot phải có cả mẫu đúng và lỗi đã xác minh
  (thiếu chủ thể, fact chỉ mô tả topic); chỉ thử mẫu đúng không kiểm được false-accept.
- Khi LLM tạo proposition/fact, quote nguyên văn chưa chứng minh phần diễn giải
  đúng: rà ký tự ngoài ngôn ngữ nguồn, đối tượng giấy tờ, phủ định, điều kiện và
  quan hệ giữa các mục liệt kê. Heading sửa đổi chỉ là locator quan hệ; không
  tự tính thành một đơn vị đáp án độc lập. Dẫn chiếu chưa giải quyết phải có
  dependency rõ, không tăng độ phủ chỉ nhờ nhắc số Điều/khoản.
- Chia nhỏ packet lớn theo đoạn nguồn có ranh giới đã xác minh; lưu raw wire,
  finish_reason và usage cho các lượt mới để phân biệt cắt output với lỗi JSON.
  Không tự kết luận hết quota từ lỗi parse. Khi người dùng yêu cầu tiếp tục đến
  hết, hạn mức thử nghiệm do agent đặt là checkpoint kiểm soát chi phí, không
  phải lý do tự bỏ các công việc độc lập còn được phép; ghi lại việc điều chỉnh
  và cộng dồn usage, không reset lịch sử.

Mỗi mẫu phải lưu câu hỏi tự nhiên, intent/topic/style, từng required fact cụ thể, các positive/partial/negative, mã văn bản và điều/khoản/điểm, chunk ID, trang PDF và URL nguồn khi xác minh được, phiên bản/hash nguồn, source group/split, verdict/lý do/người hoặc model duyệt và provenance. Không bịa metadata chưa xác minh.

- Không dùng `doc_id`, tên văn bản hoặc số lượng chunk làm nhãn topic ngữ nghĩa hay bằng chứng dataset đại diện. Trước khi đặt quota phải kiểm kê toàn corpus ở cấp proposition/answer unit, freeze taxonomy và báo riêng coverage units với query variants. Topic round-robin chỉ là thứ tự chọn, không chứng minh cân bằng toàn dataset.
- Không chia đều máy móc theo Điều. Ưu tiên phủ mỗi Điều có nội dung hữu ích trước, sau đó cấp thêm theo số proposition độc lập, độ phức tạp và nhu cầu đã đo. Paraphrase không tạo coverage mới; mốc số lượng phải qua feasibility gate và learning curve.
- Đánh giá tách candidate retrieval, conditional reranking và end-to-end. Positive không vào candidate pool là retrieval miss, không được ghi thành reranker miss. Validation dùng chọn model; test khóa đến đánh giá cuối và không dùng để sửa tiếp cùng edition.

- Candidate chứa đáp án dùng được làm positive sau kiểm chứng; không được gán negative chỉ vì không phải chunk positive ban đầu. Một câu hỏi có thể có nhiều positive.
- Đoạn hỗ trợ một phần phải giữ nhãn partial riêng; uncertain/quá ít context thì unlabeled. Chỉ nhận negative khi hỗ trợ 0 required facts, không mơ hồ, không cần thêm context, và có lý do đối chiếu cụ thể. Không tự coi chunk chưa có nhãn là negative.
- Kiểm sự liên quan cả phần mở đầu/heading được kế thừa: candidate khác điểm/khoản vẫn có thể chứa đáp án trong phần mở đầu.
- Mỗi fact phải có quote nguyên văn chứng minh. Fact chung chung như “quy định mức thu” không đủ: phải ghi mức thu, điều kiện và đối tượng thực tế cần trả lời.
- Quote đúng và nhìn thấy không đủ chứng minh fact đúng: phải kiểm nội dung fact thực sự trả lời câu hỏi. Nếu câu hỏi nêu cơ quan/chủ thể cụ thể, passage runtime phải đủ căn cứ xác định chủ thể đó; không lấy kiến thức ngoài hoặc metadata chưa đưa vào runtime để lấp chỗ thiếu.
- Câu hỏi liệt kê chung “những loại nào”, “điều kiện gì”, “hồ sơ gồm gì” không được nhận đáp án chỉ từ một điểm nếu còn điểm khác hoặc ngoại lệ được yêu cầu. Rà full passage và các đoạn lân cận để phát hiện thiếu phạm vi, nhưng chỉ dùng phần model thực sự nhìn thấy làm evidence. Qua raw/hash/token gate không chứng minh câu hỏi đã đầy đủ về ngữ nghĩa; phát hiện false-accept trong pilot phải khóa wave và rà toàn pilot trước khi tiếp tục.
- Không mặc định `heading_chain` đầy đủ hoặc đã được đưa vào runtime. Khi thấy mất phạm vi/chủ thể, đối chiếu heading với đoạn cha hoặc markdown/PDF gốc đã xác minh; không nối metadata bị cắt rồi tuyên bố đã sửa context. Đổi cách ghép passage phải dùng edition/contract mới và kiểm lại token visibility. Gate ngữ nghĩa mới chưa chạy trên baseline cũ phải ghi rõ chưa rà lại, không tự chứng nhận lại baseline chỉ vì hash/token vẫn pass.
- Sau khi sửa/tách fact, vô hiệu verdict cũ theo fact revision và rejudge các nhãn liên quan. Negative xuất ra phải chứa fact strings, query và fact hash của cùng revision với verdict mới. Đếm độ đa dạng negative theo nội dung, không chỉ chunk ID.
- Kiểm đúng query/passage mà runtime nhận, tokenizer và token limit theo manifest; hiện là pair 384 tokens với tokenizer v2. Evidence nằm ngoài vùng model thấy không đạt positive gate. Không giả query đã chuẩn hóa nếu chưa capture/kiểm chứng luồng live.
- Tối thiểu 2 negative đã kiểm chứng/câu là gate local draft hiện tại; 4–6 là mục tiêu thử nghiệm, không phải kết quả đã đạt. Ghi rõ hard/easy và cách mining; không gọi TF-IDF diagnostic là production retrieval.
- Không sửa số tiền, đối tượng hoặc điều khoản trong luật để bịa negative. Không nhận câu trùng ý chỉ để đủ số lượng; kiểm trùng và ghi hạn chế của phương pháp dedup.
- Tách train/validation/test theo source group/quan hệ nguồn đã khóa. Không dùng Gold/heldout làm train positive hoặc negative; không sinh paraphrase để che thiếu độ phủ evaluation.
- LLM judge PASS chỉ tạo nhãn Silver, không chứng nhận đúng 100%. Giữ raw response, packet/hash, reviewer và phiên bản; Codex duyệt phải ghi Codex, không giả kết quả Gemini/API.
- Khi resume/freeze, không tin riêng cờ `qualified`, `accepted` hoặc `PASS` trong file tổng hợp: dựng lại quyết định từ packet/raw, model/prompt/revision hiện hành và đầy đủ ID nguồn. Boolean phải đúng kiểu (`"false"` không phải false, boolean không được dùng làm index). Artifact duyệt semantic và split/registry phải được kiểm hash, không được bỏ qua bằng một ghi chú duyệt cuối chung chung. Bộ đếm lỗi provider phải sống qua restart; chỉ reset theo kết quả thành công thật hoặc recovery có ghi bằng chứng.
- Đủ 500 positive không đồng nghĩa train-ready. Chỉ mở train khi audit nhãn/nguồn/token/split đạt, có validation/test độc lập và baseline trên cùng giao thức đánh giá. Chỉ đưa model lên VPS sau khi validation, ONNX/INT8 parity và tài nguyên đạt gate; không thay production để thử dữ liệu chưa nghiệm thu.
- Phân biệt hợp đồng reranker với dữ liệu sinh câu trả lời: mẫu reranker có query + required facts/quotes + passage vẫn có thể hợp lệ khi thiếu prose `answer`. Reviewer phải kiểm query/facts/scope và không từ chối chỉ vì `answer=null`; nếu có answer thì vẫn kiểm đầy đủ. Trước chạy hàng loạt phải thống kê field thiếu và thử packet đại diện từng schema. Khi sửa prompt/hợp đồng, tạo revision mới, giữ raw cũ và tính chung budget đã dùng; không âm thầm sửa verdict hoặc bịa answer để lấp field.

## graphify — hướng dẫn sử dụng

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

## Sub-agent delegation

- Amendment authoring correction (2026-10-30): sửa đổi, bổ sung, thay thế và
  bãi bỏ là nội dung corpus cần dùng, không phải lý do tự loại toàn văn bản.
  Tách gate soạn câu hỏi theo nguyên văn nguồn, gate hợp nhất/hiệu lực hiện
  hành và gate TRAIN/Gold/test. Cờ quan hệ `blocked_no_source_promotion` không
  tự chứng minh mọi Điều của hai văn bản không dùng được; đối chiếu phạm vi
  Điều và quarantine thật trước khi khóa. Vẫn giữ bảo vệ Gold/heldout.
- Khi chọn câu hỏi từ văn bản đa lĩnh vực, kiểm nội dung proposition có thuộc
  giao thông đường bộ; một câu/văn bản không tự chứng minh phủ đúng domain.
  Ví dụ NĐ67 có cả bảo hiểm công trình, không lấy phần đó thay cho bảo hiểm
  xe cơ giới chỉ để đạt diversity. Model có tên trong `/v1/models` chưa chứng
  minh upstream gọi được; lỗi 404 không được gọi là hết quota.
- Lỗi usage limit của một subagent không chứng minh toàn bộ tài khoản hay
  luồng chính đã hết lượt. Kiểm trạng thái thực tế và tiếp quản phần độc lập
  còn làm được. Nếu root duyệt nhãn do worker khác soạn, ghi reviewer Codex
  `/root` và lý do/hash thật; không giả subagent đã duyệt thành công.
- Người dùng chốt cho đợt hoàn thiện question pool hiện tại: không dùng 9Router;
  Codex tự làm phần còn lại. Không gửi request tới worker/provider cho luồng
  này trừ khi người dùng đổi quyết định. Ghi rõ Codex reviewer và provider
  calls = 0 trong receipt; không gắn provenance Gemini/Claude cho việc Codex
  tự kiểm.

For every non-trivial task, always consider whether the work can be split into
independent tracks and delegated to sub-agents before executing a long
sequential workflow. Prefer delegation for parallel investigation, test
triage, code review, documentation review, and independent implementation
surfaces. Give each sub-agent a narrow scope, explicit files or questions, and
a concrete deliverable; keep integration, conflict resolution, final testing,
and user-facing conclusions in the main agent. If no callable sub-agent tool is
available in the current session, state that constraint briefly and continue
with the safest local parallelization available.

## End-to-end execution rule

When the user says `làm đi`, `tiếp tục`, `làm theo plan`, or equivalent, the
agent must continue autonomously through the current approved plan and its
next checkpoint. Do not ask for confirmation on choices already fixed by the
plan. Record each checkpoint's command, artifact, metric, and gate result,
then proceed to the next unfinished step.

The agent may stop only for missing authority or secret, destructive or
security-sensitive action, provider/quota budget exhaustion, a critical safety
failure, or an actual plan contradiction requiring a new decision. A routine
test failure is not a reason to stop: diagnose it, add a regression test, fix
it, rerun the relevant suite, and continue.

The agent must not claim `done` from a smoke test or partial result. It must
finish at the plan's explicit PASS/STOP_NOT_MET condition, commit completed
work, and provide one final Vietnamese report with completed steps, exact
artifacts, metrics, remaining blockers, and the next locked action.

## Điều kiện được ngừng làm việc

Agent chỉ được tự ngừng một luồng công việc khi đã thỏa một trong hai điều
kiện sau:

1. **Hoàn thành:** tất cả checkpoint bắt buộc của plan đã đạt PASS, artifact
   đã được tạo và kiểm tra, test/metric đã được ghi nhận, thay đổi đã commit
   (nếu có), và không còn hạng mục bắt buộc nào trong plan.
2. **Dừng có kiểm soát:** đạt điều kiện `STOP_NOT_MET` được plan định nghĩa,
   hoặc gặp blocker thật sự gồm thiếu quyền/secret, hết quota/provider, rủi ro
   phá hủy hoặc bảo mật cần người dùng quyết định, lỗi an toàn nghiêm trọng,
   hay mâu thuẫn kế hoạch không thể tự giải quyết. Khi đó phải ghi rõ lệnh,
   artifact, bằng chứng blocker và hành động tiếp theo bị khóa.

Không được ngừng chỉ vì một smoke test pass, một phần việc hoàn tất, gặp lỗi
test thông thường, cần hỏi lại lựa chọn đã được plan chốt, hoặc vì luồng dài.
Lỗi thông thường phải được chẩn đoán, sửa, thêm regression test nếu cần, chạy
lại và tiếp tục đến checkpoint kế tiếp.

Nếu người dùng nói `làm đi`, `tiếp tục`, `làm theo plan`, hoặc tương đương,
phải tiếp tục cho đến khi đạt một trong hai điều kiện trên; không được tự ý
ngắt giữa các checkpoint và không hỏi xác nhận lại các quyết định đã khóa.


## X?c minh model upstream

- `BoundedClient` ghi model y?u c?u, kh?ng x?c nh?n upstream th?c nh?n. V?i lu?ng c?n model c? th?, l?u v? ki?m `wire.model` t? raw response tr??c khi d?ng ph?n quy?t; sai ho?c thi?u alias th? gi? unlabeled, ghi ??ng provenance v? d?ng c?c batch ti?p theo ?? tr?nh ti?u th?m l??t. Kh?ng coi `/v1/models` l? b?ng ch?ng route th?c t?.


## Provider response recovery and checkpoints

- Keep raw/request/wire immutable. Parse a response in a derived revision only when the body is exactly one outer ` ```json ... ``` ` fence with no preamble or trailing text, `finish_reason` confirms completion, the upstream alias is verified, packet/prompt hashes match, and schema validation passes. Save the parsed response, its hash, and the transformation; never rewrite raw bytes to turn a parse failure into PASS.
- Persist a successful attempt before sending the next packet. Regression tests must cover fenced JSON, missing wire, persistence failure, and resume so a checkpoint error cannot lose a received result or silently send later packets.


## Provider latency limit (user decision 2026-10-30)

- For new worker requests, if no response is received within90 seconds, cancel
  that local attempt, retain its request reservation and any raw/wire evidence,
  record cancellation truthfully, and retry at most once with a smaller task.
  Do not wait300 seconds again by default or infer quota exhaustion from silence.
  This applies prospectively; do not rewrite historical timeout receipts.


## Source-group revision precedence

- When a draft/source inventory quarantine group differs from a newer frozen
  admission, verify the actual train row, exact chunk split decision, current
  component/document registry, manifests and protected-scope lineage. An older
  pre-admission flag alone is not a current conflict. Rebind only in a new
  hash-pinned derivative; keep original source bytes/family and historical flags.
  A source-group rebind never reuses a historical negative verdict for a new
  query: require exact current facts and visible passage, and recheck token and
  global source/Gold gates before TRAIN admission.


## Current question-pool provider route (2026-10-30)

- New question-pool workers must use `tools.data.question_pool_worker_route.make_client`
  and the project `.env` worker model/actual-alias configuration. Do not import
  historical `question_pool_proposition_pilot.safe_sender` for provider calls.
- Historical sender hardcodes an old HTTP model despite a different BoundedClient
  requested-model receipt; this is a verified local payload mismatch, not evidence
  of router fallback. Pinned historical sources/raw remain immutable and are not
  supported entrypoints for new work. The new CLI rejects legacy execution.
- Changing model requires its verified actual wire alias, not a silent fallback.
  Missing/mismatched wire, incomplete completion or failed parse must remove the
  response before any label adjudication. Current route timeout is at most90s.

## Coverage ledger reconciliation (2026-11-01)

- Before expanding question-pool source groups, compare canonical family coverage in the pinned relation graph against every canonical instrument in the source inventory. A family/document absent from the graph is unmapped, not an unassigned train candidate. Create a new hash-pinned crosswalk and relation closure, then re-audit Gold/validation/test and amendment-connected components before issuing any split witness. Never treat a broad structural inventory or a missing split row as authorization to TRAIN.

- Question-controller reporting rule (2026-11-01): never report a source/crosswalk mapping count as a passed or TRAIN-ready question count. Only the single current controller may report `train_admitted`; report `source_valid`, `gate_valid`, `train_admitted`, and `blocked` separately. Historical/invalidated artifacts are evidence only and must not contribute to current metrics. A parser/family or fact revision invalidates downstream unit/label/split witnesses until a hash-pinned derivative re-establishes them.

- Relation-map audit correction (2026-11-02): keep direct Gold-family matches,
  Gold-connected-component hits, quarantine/scope flags, and source-block ledger
  matches as four separate counts. `quarantined_scope` and a source-block row
  are not themselves Gold evidence. None of these counts creates an exact
  current split witness. When an aggregate crosswalk mislabels these categories,
  preserve and invalidate that revision, create a corrected immutable revision,
  and recompute the gate from the exact registries before selecting questions.
- Crosswalk field audit (2026-11-02): for every family row, verify field types
  and reconcile source-unit IDs, chunk-content hashes, source Markdown/PDF-part
  mapping, and inventory eligibility labels to the pinned source-body inventory.
  Never apply `list()` to a status string; a nonempty family rollup does not
  prove its row-level crosswalk fields are populated or correctly typed.

- Use `reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl`
  as the current question controller: only rows with `decision == "train"` are
  active TRAIN questions. The reconciliation registry's historical
  `retained_current_train_not_recertified` count of 132 is not current TRAIN
  membership; V72 has 66 current train decisions. Always compare exact IDs and
  hashes before reporting active counts.
- Do not inherit an aggregate review count when per-unit artifacts disagree.
  V53's summary says 613 reviewed, but explicit deduplicated V39–V53 review
  artifacts contain 581 distinct unit IDs. The missing 32 were reviewed in a
  Codex overlay under `reports/question-pool-coverage-stage-v1/`; preserve the
  old reports and describe this as a new derivative.
- The Silver receipt ledger has 613 bounded extracted units but
  `denominator=null` and `semantic_denominator_verified=false`. It is not a
  whole-corpus denominator. Keep it immutable, never rewrite its historical
  pin; use a separate revision/derivative for additions or fact corrections.
- A required-fact quote visible in an active positive passage does not clear an
  unsupported broader Silver fact. Keep that mapping revision-pending until a
  new source-unit fact revision passes verification. A quote absent from the
  bounded ledger but present in a hash-pinned selected source is a gap proposal,
  not an automatic ledger append or TRAIN promotion.
- Keep Gold identity mapping separate from exact membership in a current split index. A missing exact split/chunk-decision row is not a missing Gold family mapping when the chunk exists in the pinned base corpus, its canonical document/article matches the registry claim, and that family maps to a protected relation component. Report each count separately; this mapping still does not admit TRAIN or certify complete legal relation closure.
- In the 2026-11-01 coverage checkpoint, 605/613 bounded unit facts were
  source-supported and 8 need fact revision; among 96 facts in 66 current V72
  train questions, 92 map to supported units, 2 map to revision-pending units,
  and 2 are confirmed missing from the bounded ledger. These results do not
  certify whole-corpus coverage, current legal validity, or train readiness.

## Question-pool merge checkpoint (2026-11-01)

- For hash-pinned CRLF provenance artifacts, checking working-tree bytes is not
  enough: also compare each manifest hash to the Git index blob before commit.
  Use a scoped `-text` attribute and restore only bytes already matching the
  frozen manifest. Keep the historical commit and any invalidated edition's
  disposition; do not rewrite its manifest to hide a transport mismatch.
- Validate metadata text (`topic`, `intent`, `style`) for replacement/corrupt
  characters alongside query and facts. If metadata is damaged but query/facts
  remain intact, record a derived repair bound to the exact parent hash.
- For source-relative questions about a scoped regime, require that scope in the
  query/fact and in the runtime passage. If a heading crosses a page boundary,
  preserve the legal clause's own page and separately record the verified
  runtime context page span; do not claim PDF-image verification unless images
  were actually checked.
- The 2026-11-01 merged100 derivative is a source-relative audit candidate, not
  TRAIN admission: 100 IDs are distinct from the 66 current V72 IDs, so 166 is
  only a provisional distinct-ID count. If all166 later pass revalidation and
  admission under the 200-TRAIN target, 34 slots remain. Partial proposition
  overlap and whole-corpus coverage must be reported separately.

## Question-pool continuation decision (2026-11-01)

- The user selected Codex-only processing for the remaining question-pool work; do not make new 9Router/provider calls. Historical model receipts may be retained only with their true route/provenance, and Codex rejudgments must name Codex as reviewer.
- V55 audit showed the current negative source gate had accepted `split=train` without requiring `train_admitted=true`. The guard now enforces exact positive admission truth. Do not lower or bypass this gate to restore counts; create a new source-bound derivative and rejudge affected negatives.
- Passage-to-page token recall is a triage signal, not an OCR-error verdict. Keep page identity, required-fact quote support, exact passage fidelity, and whole-source approval as separate checks; a visible page or high token score alone cannot certify the whole passage or source edition.
- Never interpret an absent nested `train_admitted` field as `false`, and never conflate source-document frontmatter status with an exact current chunk split. Count each property from its actual field. Reconciliation must bind the exact current row/hash, positive chunk, current split decision, component/group witness, Gold/protected registry and source/page evidence; preserve old flags as historical metadata. This prevents false quarantine and false counts while keeping whole-document approval and current-law status separate.
- Structural source matching must be described exactly: the 10,403-body inventory
  has 531 exact family/body matches (5.10%) to bounded Silver, while 607 of 613
  Silver rows link to some inventory row and six external source references are
  separately hash-verified. These denominators differ; do not state that the
  whole inventory is linked, and never call 5.10% legal answer-unit coverage.
- Of 278 `train_source_review_candidate` bodies, 130 exactly match bounded Silver
  and 148 do not; the latter include 28 article headings and 120 substantive
  bodies awaiting proposition review. Exact absence is a review queue signal,
  not proof of a missing answer unit. The deterministic queue in
  `reports/question-pool-source-universe-reconciliation-v1/` is not admission.

## TRAIN v1 fast-lane review lessons (2026-11-01)

- Report review completion separately from source-supported bodies and TRAIN
  admission. A batch can have 100% final dispositions while some bodies are
  blocked, and a source-supported answer unit is still not a TRAIN row.
- If body text matches a pinned inventory but the current chunk `content_hash`
  differs, describe it as unresolved source-identity/hash revision. Do not call
  it an OCR text error or silently reuse the old hash; rebind in a new pinned
  derivative and rerun the source/split gates.
- A `quarantine` decision or missing current source-group closure blocks
  admission but does not by itself prove Gold/heldout leakage. Compare exact
  current family, chunk, component and Gold registry evidence; label incomplete
  protected-scope evidence as not certified.
- Fast-lane checkpoint report:
  `reports/question-pool-train-v1-fast-lane/final-summary.json`.


## Reranker validation/parity correction (2026-11-01)

- The 17-case question-pool train-v1 validation is legacy regression only, not independent model-selection validation: 12 queries overlap old model-v2 TRAIN, 2 overlap old model-v2 validation, and all 17 relevant chunks were in old-v2 TRAIN candidate pools. Never call it independent or use its score to select/reject a model. Keep Gold/test sealed.
- The v2 FP32 ONNX matches checkpoint-183 `model.safetensors` within `1e-5` on 850 identical runtime-tokenizer pairs. The existing INT8 artifact has measurable ranking/metric drift. A per-channel INT8 experiment preserved relevant-passage rank on these 17 legacy cases but is only an engineering diagnostic, not a selected model. Keep the experiment temporary; no production promotion without independent validation and resource/parity gates.
- The first independent-family audit found only an 11-question directional pilot across three legal article families (only three strict relation-component-fresh). This is too small for release/model selection; expand family-level coverage and keep full source groups atomic.
- Learning-curve-v2 was initialized from the generic Hugging Face base model rather than the verified fine-tuned checkpoint, and used the exposed legacy validation. Treat its metrics as diagnostic only; neither reject nor promote based on them.
- Record provider calls as 0, reviewer as Codex, and test as unopened for this continuation.


## Independent validation source-universe checkpoint (2026-11-01)

- `reports/question-pool-train-v1-independent-validation-universe-v1/` is only a structurally filtered candidate-family inventory. Its 60 rows are not authored validation questions, not domain-approved, not TRAIN/validation-admitted, and do not establish corpus coverage.
- The family-level filter used old model-v2 train/validation candidate and labeled passage families, full pinned source-relation closure, Gold protection, prior test/validation groups, and current TRAIN. Keep the 60 families in 59 components atomic.
- Before using a candidate, review its exact passage and page/hash, road-law domain, useful answer content, amendment/repeal scope and source quality; require independently authored query/facts/quote and frozen top-50 candidates.
- Current minimum independent validation target is 40 questions from 40 distinct relation components across at least 8 confirmed in-domain documents; prefer 50 when all pass review. Use paired bootstrap confidence intervals. If target cannot be met, record `STOP_NOT_MET_INDEPENDENT_VALIDATION_SIZE`; do not select a model.

## Independent validation40 completion (2026-11-01)

- Current cases are `reports/question-pool-train-v1-independent-validation40-v2/validation.jsonl`; v1 is superseded because independent Codex review found case04's broad conditions query exceeded its fact. V2 narrows only that query; keep v1 and its receipts immutable.
- `reports/question-pool-train-v1-independent-validation40-preflight-v2/` verifies 40 cases, 40 distinct source-relation components, 8 canonical documents, exact source/hash/page binding, 40 visible runtime quotes (max pair149/384 tokens), and 2,000 pinned candidate identities. Provider calls 0; Gold/test contents unopened. This is source-relative validation, not new TRAIN admission or whole-PDF/current-law certification.
- The 40-case set deliberately uses easy direct single-intent questions; 32/40 come from two laws. Do not present its scores as full-domain, conversational, or difficult-case performance. Each case has one verified positive; other pool passages remain unlabeled rather than negative.
- Baseline v2 scores on this set: BM25 MRR@10 0.87417/nDCG@10 0.90467; existing INT8 reranking MRR@10 0.975/nDCG@10 0.98155, hit@10 40/40. No new model was trained or selected. The locked +0.02 nDCG selection delta would require 1.00155, so the improvement-selection branch emits `STOP_NOT_MET_VALIDATION_HEADROOM`. Never lower a locked threshold after viewing scores or infer a need to train from this saturated easy set.
- Count unresolved facts and affected questions separately: four fact/coverage-ledger issues among 66 current TRAIN questions do not prove exactly four invalid questions or justify an automatic 66-minus-4 calculation. A ledger mapping gap is not by itself an unsupported source fact.

## Canonical-family mismatch in appendix notes (2026-11-01)

- If a passage is physically in an appendix/table/note but inherits an Article family from parser context, record it as a structural family mismatch, not OCR corruption. Keep the pinned source edition and prior question bytes unchanged; quarantine affected questions from TRAIN until a new appendix family/source-group revision, exact split witness, protected-lineage check, and label rejudgment are complete. An Article-level witness cannot be reused just because the same PDF/document is involved.
- A source-relative question with an exact quote can still be useful when its broader Silver unit fact is unsupported. Create a hash-pinned narrower fact/unit revision proposal and rejudge the affected mapping; do not mark the old bounded-ledger row covered or mutate the pinned ledger silently.
- When manually resolving coverage crosswalks, separate full-unit coverage from scoped subsets, summaries, unions, and shared consequences. A subset mapping must never count as full coverage of all facts in its bounded unit. Gap proposals remain outside the ledger and outside TRAIN until reviewed in a new derivative.
- When a source phrase is repeated across clauses or its subject/condition is inherited from a lead-in, a short phrase match is insufficient for a coverage revision. Bind and hash the complete local clause/heading context needed to verify the fact, and confirm it remains visible in the selected passage. Do not broaden the required fact beyond that context.


- Merge100 crosswalk v7 (2026-11-01): exact quote/chunk match is only source evidence, not full unit-scope evidence. Review each required fact against bounded-unit propositions; narrow multi-unit candidate sets to the relevant units and label exact/full, scoped subset, or union. Preserve inherited hashes as pass-through and separately pin the exact current question-row hash; hash raw UTF-8 fact/quote bytes using a clearly named field. Bind review receipts to the hash of the persisted full artifact bytes, not an in-memory subset. On Windows, hash after writing or force LF; keep hash-pinned report directories `-text`. V5/V6 artifacts are invalidated trial receipts; v7 is the current 100-row review. Root review confirmed 78 additional rows; all 100 have source quote checks, 96 unit mappings, 4 gap/family blockers, but zero TRAIN admissions and zero Silver mutations. Six V3 fact proposals are source-supported only, not current-law certified.


## Durable checkpoint — question-pool lineage/evaluation (2026-11-01)

- ND-156 Notes 1/2 are in Appendix I; physical PDF page 17 shows the notes and Article 29 ends on page 13. Never reuse the Article 29 family/chunk witness. Audit `reports/unified37-question-lineage-audit-v1/audit.json`: eligible138 has no exact Appendix-I family/chunk; absence of the new family from registries does not prove heldout safety. Keep the two rows pending runtime revision, exact split witness, and protected-scope binding.
- Relation-map recognizes explicit `phu_luc_<Roman|Arabic numeral>` families, but this is identity parsing only; missing component decisions still fail closed. Regression test confirms no TRAIN admission.
- Validation40 baseline nDCG@10=.9815464877; locked +.02 target becomes 1.0015464877, mathematically impossible. Preserve as regression; do not lower retrospectively. Independent test40 not found. Gold/test question text remains unopened.
- Unit/candidate rejudge v1 reviewed 7 questions/27 candidates (7 full, 20 none; labels unchanged); 5 consolidated proposals map 6 facts; Silver 613 unchanged, admissions 0, provider calls 0.


## Durable parser checkpoint — ND-156 appendix split (2026-11-01)

- Root cause: the legal Markdown splitter kept the last ArticleSegment open through trailing appendices, so Appendix I Notes 1/2 received Article 29 chunk families. Splitter now recognizes explicit Roman/Arabic `Phụ lục N` headings, closes the article segment, preserves table/page blocks, and carries “Ghi chú:” into each numbered note chunk. Candidate output: `reports/unified37-nd156-appendix-family-v1/`; no base/runtime mutation or TRAIN admission.
- ND-156 candidate build: 221 chunks, 29 articles, six appendix families. Notes map to `ND-156-2024::phu_luc_i::0135` and `::0136`; both exact source quote bindings point to physical page17/printed page4. Pinned base has 5,030 chunks/19 docs and no ND-156, so this output is only a candidate extension.
- The old Article 29 witness is invalid for the new family. Exact split/protected-scope registry proof is still absent; keep both questions pending. Parser/splitter tests were 26 passed at the initial checkpoint and 40 passed after adding appendix-only, relation-map, rejudge, and reconciliation coverage. A read-only parse of all 37 unified Markdown sources completed with 37/37 parsed, 0 exceptions, 0 duplicate chunk IDs, 10 documents with 3,579 appendix chunks total. It reports 34 existing preamble warnings; this audit did not modify or suppress them.


## Pilot5 current TRAIN admission checkpoint (2026-11-01)

- User explicitly directed the five source-reviewed pilot questions into the current reranker TRAIN dataset after their pre-controller gates passed. Current pointer: `reports/question-pool-controller-v2/current-controller.json`; revision `current-merged100-r1`; exactly 5/100 lifecycle rows are admitted and exported as 25 query-passage pairs (5 positive, 20 negative). This is dataset admission only; no model training or promotion occurred.
- The other 95 merged100 rows remain `BLOCKED` with `not_revalidated_in_current_controller_revision`; do not count them as reviewed or train-eligible. The current 100-row controller is a lifecycle/status ledger, not completion of full semantic migration for those 95.
- Verify current membership only from the current pointer, registry, and `tools.data.verify_question_controller_current`; do not infer admission from the pilot prepublication artifact. Source review is limited to cited PDF page spans and does not certify whole-document OCR approval or current legal validity. Provider calls were 0 and Gold/test question text remained unopened.


## Next-ten question admission checkpoint (2026-11-01)

- Current pointer is now `reports/question-pool-controller-v2/current-controller.json` -> `current-merged100-r2`. The immutable r1 controller remains historical. Read-only verification confirms 100 unique lifecycle rows: 15 source-valid/gate-valid/TRAIN-admitted, 85 blocked as not revalidated in r2.
- The next ten were source-reviewed against the pinned ND-156 PDF pages and exact current source/split witnesses. The set includes the prior five plus ten newly admitted rows; it is not a completed 100-question migration. Export contains 69 pairs (15 positive, 54 fully unsupported negatives), max 201/384 tokens. Six partial candidates in the new ten remain partial and are excluded from negatives and training pairs.
- A candidate physically on ND-156 PDF page 32 was initially inherited as Article 29 by parser context; visual review confirmed it is an Appendix III sample. A derived Appendix III witness/family is used in r2; treat this as a structural family correction, not OCR corruption. Do not reuse the Article 29 witness.
- The r2 admission-evidence artifact remains immutable. Its v1 metadata correction contains a corrupted display string for the Appendix III family; use `admission-evidence-correction-v3.json`, which records the correct family and pins the valid v1 correction hash without changing any admission gate. The intermediate v2 attempt is retained as `.invalidated` files with disposition `INVALIDATED_MALFORMED_JSON_TRAILING_LITERAL`, so consumers do not parse it as JSON.
- Targeted controller tests: 21 passed. Full repository test collection is blocked by missing unrelated runtime module `traffic_rag.runtime.role_aware_numeric_guard_v2`; do not report the whole suite as passing. Graphify was updated (14,725 nodes, 44,811 edges, 499 communities); its existing SQL extractor warning says `tree_sitter_sql` is absent and 9 SQL files were skipped.
- Provider calls 0; Gold/test question text unopened; no model training or promotion; cited-page review does not certify whole-document OCR or current legal validity. Continue with the next ten only after recording exact current source, split, component, and protected-scope evidence; preserve partial labels and immutable revisions.


## Next-15 source-unit crosswalk decision (2026-11-01)

- The 15-row batch `b01-013..025` plus `pilot50-026/027` is current in `reports/question-pool-controller-v2/current-controller.json` as `current-merged100-r4`: 30 TRAIN-admitted total, 70 not revalidated. The earlier `r3` is preserved as historical.
- Three exact-quote mappings (`b01-020`, `b01-022`, `b01-024`) were resolved only through a new question-scoped Codex review of existing hash-pinned Silver units. The derivative records the precise unit IDs, source chunk, quote, PDF page and hashes; the Silver unit ledger and old crosswalk were not edited. This verifies only those required facts and does not approve an entire unit, OCR edition, or legal validity. Future unit gaps may use the same evidence-bound review, but must not be auto-appended or promoted based on selected-unit IDs alone.
- The partial-label audit found overlapping candidates for list/retention questions; preserve `partial` labels and exclude them from negative training pairs. Current r4 has 13 partial candidates, 30 questions, 137 pairs, maximum 351/384 tokens. Gold/test text stayed unopened and provider calls were zero.


## Next-20 question admission checkpoint (2026-11-01)

- The next batch is `unified37-pilot50-028..037` and `039..048`; ID 038 was already admitted in r4. Current pointer is `reports/question-pool-controller-v2/current-controller.json` -> `current-merged100-r5`. The immutable parent questions, r4 controller outputs, bounded-unit ledger, and source crosswalk were preserved.
- Codex reviewed 20 questions against pinned source Markdown and 15 cited PDF page images, and checked exact current split witnesses, protected groups, source families, bounded units, quote visibility, and pair384. All 20 passed and are now current TRAIN admissions; total 50/100 rows and 225 pairs (50 positive, 175 negative), maximum 351/384 tokens. There are 25 partial candidates total; 12 are new and excluded from negative training pairs. Duplicate bounded-unit references were collapsed by content in the derivative only. Provider calls 0; Gold/test text unopened. This admits data only; it does not train/promote a reranker or certify full source editions/current legal validity.
- Targeted regression: 27 passed across next20, next15, batch, publish, contract, and admission tests; authoritative controller verifier PASS. One initial new-test failure was a stale assertion requiring zero partials; corrected it to assert the 12 evidence-backed partial labels and valid 0-based fact indices. Do not relabel partial candidates as negatives to satisfy a test.
- Question query wording may combine several required facts. For future runtime query handling, keep the original user question and gold query intact, decompose it into retrieval subqueries/claims, retrieve evidence per claim, then assemble one response with citations. Do not replace a compound training/evaluation question with unrelated standalone questions or count decomposition variants as new source coverage.
- Historical next-pool instruction, superseded by merged150-r7 below: do not infer unreviewed rows are admitted; always recheck exact current membership and every source/split/protected/label/token gate before publishing.


## Historical checkpoint — remaining50 controller r6 (2026-11-02; superseded by r7)

- Current question pointer is `reports/question-pool-controller-v2/current-controller.json` -> `current-merged100-r6`. The 100-question lifecycle has 98 current TRAIN admissions and two reviewed blocked rows; 455 query-passage pairs (98 positive, 357 negative), max 376/384 tokens.
- The remaining 50 were source-reviewed: 48 passed all source/unit/label/token/exact-split/protected-scope gates. `unified37-b02-b-006` stays blocked because its source quote is absent from the bounded Silver unit ledger; treat as a gap proposal and do not silently append/mutate Silver. `unified37-b02-a-031` stays blocked because its ND-156 passage is structurally mis-familyed as Article 29 while physically in Appendix I; do not reuse the Article 29 witness.
- Existing PDF/Markdown source files were not re-OCRed or edited. PDF page images were rendered only for visual source verification. Current r6 receipt/manifest records `ocr_rerun=false`; Gold/test contents remained unopened; provider calls 0; no model training/promotion occurred.
- Verification: authoritative current-controller verifier PASS; targeted tests 27 passed. Exact artifacts and next actions are in `reports/question-pool-controller-v2/PLAN.md`. Keep r6 current until each blocked row receives a new hash-pinned source/unit or appendix-family revision and independently passes every gate.


## User decision — train-pool size and leakage-safe splits (2026-11-02)

- Do not cap the train pool at 200. Working target is 200–250 distinct, source-supported TRAIN questions, subject to proposition inventory and split feasibility; r7 has 148, so 52 more reaches 200 and 102 more reaches 250. These are not quotas to fabricate.
- Keep validation and test counts separate from TRAIN. Keep protected Gold/test data out of TRAIN; verify exact hashes/split status before use.
- Split by `source_group_id` and relation component before question authoring; amendment-connected instruments stay together. Never random-split question rows/paraphrases/chunks from the same source group across TRAIN/validation/test.
- Measure coverage by physical PDF part, legal instrument/relation group, and distinct answer proposition. PDFs without direct question coverage need scope classification; do not force questions from form-only/appendix PDFs. See `reports/question-pool-controller-v2/PLAN.md`.


## Durable checkpoint — next50 controller r7 (2026-11-02)

- Current pointer: `reports/question-pool-controller-v2/current-controller.json` -> `current-merged150-r7`. Current controller has 150 lifecycle rows, 148 TRAIN admissions, 2 blocked historical rows, and 755 pairs (148 positive, 607 negative); maximum runtime pair is 268/384 tokens. The new wave admitted 50/50.
- New rows cover four PDFs only: ND-166 (32), LAW-TTATGTDB-2024 P2 (12), TT-11 (4), and LAW-DUONGBO-2024 (2), across 12 articles. This is not whole-corpus coverage; ND-166 is 64% of the wave. Inventory source propositions and widen document coverage before selecting another 50.
- Exact source/split evidence was checked for 54 source units in 5 source groups; no source-unit or normalized positive-passage overlap with current TRAIN. Every new question has one required fact, one positive and five distinct negatives. Keep partial candidates out of negatives. Two r6 blockers remain unchanged: `unified37-b02-b-006` (bounded Silver-unit gap) and `unified37-b02-a-031` (Appendix I family mismatch).
- Source Markdown, source PDF hashes/page bounds, admitted unit and base chunk are bound in artifacts. Physical PDF page counts were range-checked; PDF page images were not visually reviewed in r7. Do not claim image-level verification or current-law validation.
- 19 query derivatives were narrowed because the authored query named an actor absent from the visible runtime passage; originals and reasons remain recorded. One d/đ candidate was excluded for manual locator review. Do not infer a legal actor from an omitted heading.
- Artifacts: `reports/question-pool-controller-v2/merged150-r7/review.html`, `run-result.json`, and `artifact-registry-current-r7/`. Targeted tests: 16 passed; authoritative verifier: verified=true, zero issues, one current registry. Gold/test text unopened; provider calls 0; no OCR rerun, model training or model promotion.
- Durable implementation lesson: the publisher/verifier must validate the dynamic lifecycle count and revision identity instead of assuming 100 rows. Exact source Markdown evidence can be ordered fragments (for example, a heading and selected point separated by sibling text); verify exact fragments in order without pretending they are contiguous. A source query must not demand an actor absent from the passage actually visible to the runtime.
- Next action: inventory all remaining authored propositions and admitted source units by physical PDF, relation/source group, article and distinct proposition; check remaining split witnesses and protected families. Do not start another concentrated batch from the same four PDFs or claim 200–250 is feasible until this inventory passes. Keep old revisions immutable and Gold/validation/test out of TRAIN.


## Durable checkpoint — document coverage quotas (2026-11-02)

- Current r7 TRAIN is 148 questions across 17/37 physical PDF parts and 17/33 canonical instruments. Twenty PDF parts have zero TRAIN rows. The zero count is not an eligibility decision; sources may be form-only, protected, split-pending, or out of road-law scope.
- The semantic denominator is unverified (`question-pool-coverage-inventory-v2`: `STOP_DENOMINATOR_NOT_VERIFIED`, zero verified denominator units; source-body inventory has `verified_semantic_denominator=null`). Do not invent an optimal lifetime quota from chunks or question counts.
- Current concentration: ND-166 32/148 (21.6%); ND-156 and ND-158 P1 19 each. Seven covered parts have 1–4. Two positive chunks/source hashes are reused by two question pairs each, but the question facts have different scoped meanings; never call repeated chunk identity a duplicate proposition without checking facts, subject, condition and quote.
- `tools/data/question_pool_document_coverage.py` generates `reports/question-pool-controller-v2/document-coverage-r1/` and r2. For a future 50-wave, apply max 5 per physical PDF part, max 8 per canonical instrument across parts, max 2 per article family; provisional cumulative stop 40 per part absent a hash-pinned proposition-capacity review. Prioritize eligible zero/low-count parts; underfill rather than exceed caps or paraphrase.
- Quota selector runs only after evidence gates. Require exact source review, road-domain, TRAIN split witness, protected-scope, distinct proposition, semantic labels and runtime pair384, with a SHA-256 receipt for each gate plus query/passage hashes. These are candidate admission evidence requirements, not booleans inferred from the quota report.
- Source inventory metadata lists 37 PDF parts/33 instruments, but the local `unified37/v1` source bundle lacks 37 PDF copies and one Markdown copy. All 38 exact-hash originals were found at manifest-pinned external paths; report status `PARTIAL_WITH_EXACT_HASH_ALTERNATE`. Do not describe the local source bundle as self-contained. Source approval/current legal validity remain unassessed.
- No question was added in this quota-control step; current controller remains r7 with 148 TRAIN/150 lifecycle/755 pairs. Gold/test were unopened, provider calls 0, and no OCR/model training occurred. Coverage inventory and quota contract: `reports/question-pool-controller-v2/document-coverage-r2/` and `PLAN.md`.

## Durable checkpoint — next50 feasibility (2026-11-02)

- The current reviewed source universe cannot certify 50 more TRAIN questions under the frozen coverage caps. The 278-row source-body queue is only structural and unreviewed semantically; a greedy quota upper-bound selects 22 distinct bodies, not questions or admissions. Keep this distinction in every report.
- Of 20 zero-TRAIN PDF parts, only LAW-TTATGTDB P1 (21 bodies) and TT-40-2025-BXD (11) currently appear in the structural train-source-review queue. Most others are protected-only or lack train-source candidates; some are split-pending. Appendix/form and relation scope remain unassessed, so do not call them eligible or unavailable conclusively.
- The 43 unused author drafts are still drafts, mostly ND-166, and cannot fill the wave by paraphrase. Preserve per-part/instrument/article caps and the cumulative ND-166 soft stop. First semantically review source bodies and establish question-level source/split/protected/fact/token witnesses; only then publish questions. Feasibility receipt is `reports/question-pool-controller-v2/next50-r8-feasibility/`.
- Refined against the active r7 relation groups: 63 substantive source bodies have v4 exact source-unit admission and map to one of the five active r7 TRAIN components with no overlap to current positive units; frozen quotas select 10 for further semantic review. The 43 leftover authored rows contain 32 one-fact/one-positive drafts, but only 6 fit current caps; these still need re-review, negatives and pair384. Neither 10 nor 6 are admissions. New questions outside these groups need a separate hash-pinned relation/split revision and protected-scope audit before use.


## Durable checkpoint — next50 partial r8 (2026-11-02)

- Current controller is `current-merged160-r8`: **158 TRAIN / 160 lifecycle / 815 pairs** (158 positive, 657 negative), 2 prior blocked rows. The authoritative verifier and r7/r8/relation-map-v4 output hashes pass. R8 admitted only **10 of the requested 50**; report the wave as underfilled by 40, never as a completed 50.
- The 10 new rows each have one source-supported required fact, one positive, five distinct negatives, exact current split witnesses, protected-scope evidence and pair384. New source parts: LAW-DUONGBO-2024 (2), LAW-TTATGTDB-2024 P2 (3), ND-166-2024 (5); max pair 269/384 tokens. Source PDF page bounds were checked but images were not visually reviewed. Provider calls 0; Gold/test question text unopened; no model training or current-law certification.
- Relation crosswalk v4 maps 492 canonical families and its hashes reconcile, but 0/4,769 structural rows have exact current r7 source-unit witnesses; 11/15 relation obligations remain blocked and the crosswalk admits 0 questions. Structural mappings or the 22-body upper bound are not question/split evidence. The remaining 40 require new source units plus relation/protected closure and exact split witnesses; do not relax 5/part, 8/instrument, 2/article caps or paraphrase/reuse passages.
- Runner: `py -3 -X utf8 -m tools.data.run_question_pool_controller_v2_r8_partial`. Invoke as a module from repo root; direct script invocation may omit the repo root from `sys.path`. Keep all user temp files untouched. The initial two prepublication attempts are preserved with invalidation receipts; only `merged160-r8-rebuild2` published.
- Windows PowerShell text piped into Python must set `$OutputEncoding` and console output to UTF-8; verify query bytes/text before writing hash-pinned artifacts. Keep invalid preflight outputs immutable with explicit dispositions. Do all validation before mutating the current pointer.

## Durable checkpoint — post-r8 capacity reconciliation (2026-11-02)

- Current pointer is `current-merged160-r8`; read-only verifier PASS: 158 TRAIN / 160 lifecycle / 815 pairs; 2 blocked rows.
- The 10-row active-group source-review queue is fully consumed by r8. The 34 remaining source-authored draft IDs after accounting for r7 and r8 all map to ND-166-2024, whose 5-per-PDF-part cap for this wave is already full. Do not add these drafts to the same wave.
- Relation expansion still has 0/4,769 exact source-unit split witnesses and 11/15 scoped obligations blocked. No additional admission is supported. Receipt: `reports/question-pool-controller-v2/next50-r9-capacity/`.
- Next locked action: resolve the remaining source/relation/protected-scope obligations in a new pinned revision, then rebuild components and exact split witnesses before more authoring. Keep caps and Gold/test isolation; underfill rather than reuse or paraphrase. Provider calls remain 0 for this pool.
