// ============================================================================
// LEGAL AI WORLD — Structured Domain, Zone, Video, AI Guide & Presentation Data
// Nguyên tắc nghiêm ngặt:
// - KHÔNG tự bịa điều luật hay kết luận pháp lý ngoài dữ liệu Backend.
// - KHÔNG tự gán PASS giả cho kết quả kiểm chứng trích dẫn.
// - KHÔNG tạo đường dẫn video .mp4 giả khi chưa có tệp thực tế (đánh dấu VIDEO COMING SOON).
// ============================================================================

window.LegalWorldData = (function () {
  // --------------------------------------------------------------------------
  // 1. Camera Views & 5 Main Zones + Central Citadel
  // --------------------------------------------------------------------------
  const ZONES = {
    overview: {
      id: 'overview',
      code: 'TRUNG TÂM',
      name: 'Legal AI Citadel',
      viTitle: 'Quảng trường Trung tâm Pháp luật',
      subtitle: 'Toàn cảnh thế giới công nghệ tra cứu pháp luật thông minh',
      color: '#D4AF37',
      accent: '#22D3EE',
      cameraPos: [30, 24, 30],
      target: [0, 1.8, 0],
      agentPos: [3.2, 0, 5.2],
      videoId: 'video-01',
      guideSpeech:
        'Chào mừng bạn đến với LEGAL AI WORLD! Đây là không gian 3D tương tác mô phỏng kiến trúc hệ thống Trợ lý Tra cứu Pháp luật Việt Nam gồm 5 phân khu: Legal Discovery, RAG Library, AI Agent Center, Citation Validator và Demo Arena. Hãy nhấn vào bất kỳ công trình nào để khám phá!',
    },
    discovery: {
      id: 'discovery',
      code: 'KHU VỰC 01',
      name: 'Legal Discovery',
      viTitle: 'Quảng trường Khám phá Pháp luật',
      subtitle: '11 lĩnh vực pháp luật & ngân hàng câu hỏi thực tế của dự án',
      color: '#38BDF8',
      accent: '#0EA5E9',
      position: [-15, 0, -10],
      cameraPos: [-24, 13.5, 2],
      target: [-15, 1.5, -10],
      agentPos: [-9.8, 0, -6.5],
      videoId: 'video-01',
      guideSpeech:
        'Chào mừng đến Khu vực 01 — Legal Discovery! Xung quanh quảng trường là 11 biểu tượng 3D đại diện cho các lĩnh vực pháp luật phổ biến. Dữ liệu văn bản và câu hỏi mẫu được đồng bộ trực tiếp từ kho dữ liệu thực tế của dự án.',
    },
    rag: {
      id: 'rag',
      code: 'KHU VỰC 02',
      name: 'RAG Library',
      viTitle: 'Thư viện Tri thức Pháp luật & Qdrant',
      subtitle: 'Truy xuất văn bản theo cấu trúc Điều/Khoản/Điểm & Vector Search',
      color: '#22D3EE',
      accent: '#06B6D4',
      position: [15, 0, -10],
      cameraPos: [25, 12.5, 1.5],
      target: [15, 2.2, -10],
      agentPos: [10.2, 0, -6.5],
      videoId: 'video-02',
      guideSpeech:
        'Đây là Khu vực 02 — RAG Library! Tại đây, văn bản pháp luật được tách nhỏ chuẩn cấu trúc Phần–Chương–Mục–Điều–Khoản–Điểm, chuyển thành vector embedding và truy xuất chính xác trên phiên bản ACTIVE bằng Qdrant.',
    },
    agent: {
      id: 'agent',
      code: 'KHU VỰC 03',
      name: 'AI Agent Center',
      viTitle: 'Trung tâm Xử lý Trí tuệ Nhân tạo',
      subtitle: 'Phân rã câu hỏi đa vấn đề, lập kế hoạch & tổng hợp đa văn bản',
      color: '#60A5FA',
      accent: '#3B82F6',
      position: [15, 0, 12],
      cameraPos: [24.5, 12.5, 22.5],
      target: [15, 2.2, 12],
      agentPos: [10.0, 0, 8.8],
      videoId: 'video-03',
      guideSpeech:
        'Khu vực 03 — AI Agent Center là bộ não điều phối bằng LangGraph. Với các tình huống pháp lý phức tạp, Agent tự động phân tách thành nhiều vấn đề pháp lý con, tạo truy vấn đa văn bản và tổng hợp lập luận có căn cứ.',
    },
    validator: {
      id: 'validator',
      code: 'KHU VỰC 04',
      name: 'Citation Validator',
      viTitle: 'Trung tâm Kiểm chứng Trích dẫn Pháp luật',
      subtitle: 'Khu vực cốt lõi — Đối chiếu Claim & Evidence theo 6 tiêu chí, chống bịa luật',
      color: '#F59E0B',
      accent: '#D4AF37',
      position: [-15, 0, 12],
      cameraPos: [-24.5, 12.5, 22.5],
      target: [-15, 2.2, 12],
      agentPos: [-10.0, 0, 8.8],
      videoId: 'video-04',
      guideSpeech:
        'Đây là trái tim của dự án — Khu vực 04: Citation Validator! Mọi nhận định pháp lý đều phải qua bước trích xuất Claim, đối chiếu Evidence thật trong kho văn bản và chấm trạng thái PASS / FAIL / INSUFFICIENT EVIDENCE. Tuyệt đối không tạo PASS giả!',
    },
    arena: {
      id: 'arena',
      code: 'KHU VỰC 05',
      name: 'Demo Arena',
      viTitle: 'Sân khấu Trình diễn Hệ thống',
      subtitle: 'Trải nghiệm toàn bộ luồng RAG → Agent → Citation Validator trực tiếp',
      color: '#34D399',
      accent: '#22D3EE',
      position: [0, 0, -18],
      cameraPos: [0, 13.5, -4],
      target: [0, 2.4, -18],
      agentPos: [4.2, 0, -13.5],
      videoId: 'video-05',
      guideSpeech:
        'Chào mừng đến Sân khấu Demo Arena — tâm điểm của buổi bảo vệ đồ án! Bạn có thể chọn tình huống pháp luật thực tế để chạy trực tiếp toàn bộ quy trình 7 bước, xem 5 video minh họa hoặc chuyển sang Giao diện Tra cứu Thực tế.',
    },
  };

  // --------------------------------------------------------------------------
  // 2. 11 Legal Discovery Domains (Mapped honestly to real Backend data)
  // --------------------------------------------------------------------------
  const LEGAL_DOMAINS = [
    {
      id: 'lao-dong',
      name: 'Lao động',
      shortName: 'Lao động',
      icon: 'briefcase',
      color: '#38BDF8',
      emblemType: 'briefcase',
      questionDomain: 'LAO ĐỘNG',
      docKeywords: ['lao động', 'bảo hiểm xã hội'],
      description:
        'Quan hệ lao động, hợp đồng lao động, tiền lương, thời giờ làm việc, nghỉ ngơi và chấm dứt hợp đồng lao động.',
      commonIssues: [
        'Ký kết, thử việc và chấm dứt hợp đồng lao động',
        'Nghĩa vụ báo trước khi đơn phương chấm dứt hợp đồng',
        'Tiền lương, làm thêm giờ và giải quyết tranh chấp lao động',
      ],
    },
    {
      id: 'dat-dai-nha-o',
      name: 'Đất đai và nhà ở',
      shortName: 'Đất đai & Nhà ở',
      icon: 'home',
      color: '#34D399',
      emblemType: 'house',
      questionDomain: 'DÂN SỰ',
      questionCategories: ['Đất đai', 'Nhà ở'],
      docKeywords: ['đất đai', 'nhà ở'],
      description:
        'Quyền sử dụng đất, cấp giấy chứng nhận, chuyển nhượng, sở hữu và giao dịch mua bán, cho thuê nhà ở.',
      commonIssues: [
        'Điều kiện chuyển nhượng, tặng cho quyền sử dụng đất',
        'Giao dịch mua bán, thuê mua và sở hữu nhà ở',
        'Tranh chấp ranh giới, thu hồi đất và bồi thường',
      ],
    },
    {
      id: 'hon-nhan-gia-dinh',
      name: 'Hôn nhân và gia đình',
      shortName: 'Hôn nhân & GĐ',
      icon: 'users',
      color: '#F472B6',
      emblemType: 'rings',
      questionDomain: 'DÂN SỰ',
      questionCategories: ['Hôn nhân và gia đình'],
      docKeywords: ['hôn nhân và gia đình'],
      description:
        'Điều kiện kết hôn, quan hệ tài sản chung — tài sản riêng vợ chồng, ly hôn, quyền nuôi con và cấp dưỡng.',
      commonIssues: [
        'Điều kiện kết hôn và chế độ tài sản vợ chồng',
        'Thủ tục ly hôn thuận tình và đơn phương ly hôn',
        'Quyền trực tiếp nuôi con và nghĩa vụ cấp dưỡng',
      ],
    },
    {
      id: 'thua-ke',
      name: 'Thừa kế',
      shortName: 'Thừa kế',
      icon: 'scroll-text',
      color: '#FBBF24',
      emblemType: 'scroll',
      questionDomain: 'DÂN SỰ',
      questionCategories: ['Thừa kế'],
      docKeywords: ['dân sự', 'tố tụng dân sự'],
      description:
        'Di chúc hợp pháp, hàng thừa kế theo pháp luật, người thừa kế không phụ thuộc nội dung di chúc và phân chia di sản.',
      commonIssues: [
        'Điều kiện có hiệu lực của di chúc',
        'Phân chia di sản theo pháp luật và các hàng thừa kế',
        'Thời hiệu khởi kiện yêu cầu chia di sản thừa kế',
      ],
    },
    {
      id: 'giao-thong',
      name: 'Giao thông',
      shortName: 'Giao thông',
      icon: 'car',
      color: '#22D3EE',
      emblemType: 'traffic',
      questionDomain: 'GIAO THÔNG',
      docKeywords: ['giao thông', 'đường bộ', 'tốc độ', 'tải trọng', 'bến xe'],
      description:
        'Quy tắc tham gia giao thông đường bộ, giấy phép lái xe, tốc độ, khoảng cách an toàn và xử phạt vi phạm hành chính.',
      commonIssues: [
        'Quy tắc lưu thông, tốc độ và khoảng cách an toàn',
        'Hạng giấy phép lái xe, độ tuổi và điểm giấy phép',
        'Xử phạt vi phạm trật tự an toàn giao thông đường bộ',
      ],
    },
    {
      id: 'hop-dong-dan-su',
      name: 'Hợp đồng và dân sự',
      shortName: 'Hợp đồng & DS',
      icon: 'file-signature',
      color: '#60A5FA',
      emblemType: 'contract',
      questionDomain: 'DÂN SỰ',
      questionCategories: ['Hợp đồng', 'Vay nợ', 'Bồi thường thiệt hại'],
      docKeywords: ['dân sự', 'biện pháp bảo đảm', 'sở hữu trí tuệ'],
      description:
        'Giao kết và thực hiện hợp đồng dân sự, vay tài sản, biện pháp bảo đảm nghĩa vụ và bồi thường thiệt hại ngoài hợp đồng.',
      commonIssues: [
        'Hình thức hợp đồng, điều kiện có hiệu lực và vô hiệu',
        'Hợp đồng vay tài sản, lãi suất và đăng ký biện pháp bảo đảm',
        'Trách nhiệm bồi thường thiệt hại và giải quyết tranh chấp dân sự',
      ],
    },
    {
      id: 'kinh-doanh-doanh-nghiep',
      name: 'Kinh doanh và doanh nghiệp',
      shortName: 'Kinh doanh & DN',
      icon: 'building-2',
      color: '#818CF8',
      emblemType: 'tower',
      questionDomain: null,
      docKeywords: ['sở hữu trí tuệ', 'doanh nghiệp', 'thương mại'],
      description:
        'Phạm vi pháp lý liên quan đến hoạt động kinh doanh, sở hữu trí tuệ thương mại và quản trị doanh nghiệp.',
      commonIssues: [
        'Quyền sở hữu công nghiệp, nhãn hiệu và bản quyền (có trong Luật SHTT)',
        'Thành lập doanh nghiệp & quản trị công ty (sẵn sàng mở rộng nạp thêm văn bản)',
      ],
    },
    {
      id: 'hanh-chinh-giay-to',
      name: 'Hành chính và giấy tờ',
      shortName: 'Hành chính & Giấy tờ',
      icon: 'stamp',
      color: '#A78BFA',
      emblemType: 'badge',
      questionDomain: 'GIÁO DỤC',
      docKeywords: ['giáo dục', 'tuyển sinh', 'đào tạo', 'nghị quyết', 'nghị định'],
      description:
        'Thủ tục hành chính, quy chế giáo dục — đào tạo, tuyển sinh và văn bản hướng dẫn thi hành của cơ quan nhà nước.',
      commonIssues: [
        'Quy chế đào tạo, tuyển sinh và hỗ trợ sinh viên (có trong kho dữ liệu)',
        'Thủ tục giấy tờ hành chính công (sẵn sàng mở rộng nạp thêm văn bản)',
      ],
    },
    {
      id: 'hinh-su-to-tung',
      name: 'Hình sự và tố tụng',
      shortName: 'Hình sự & Tố tụng',
      icon: 'gavel',
      color: '#FB7185',
      emblemType: 'gavel',
      questionDomain: null,
      docKeywords: ['tố tụng'],
      description:
        'Trình tự, thủ tục khởi kiện, giải quyết vụ án tại Tòa án (hiện có Bộ luật Tố tụng dân sự; phần Bộ luật Hình sự đang chờ bổ sung vào kho văn bản).',
      commonIssues: [
        'Thẩm quyền Tòa án, chứng cứ và trình tự tố tụng dân sự',
        'Quy định pháp luật hình sự (chưa nạp vào kho văn bản hiện tại)',
      ],
    },
    {
      id: 'thue',
      name: 'Thuế',
      shortName: 'Thuế',
      icon: 'landmark',
      color: '#F59E0B',
      emblemType: 'coin',
      questionDomain: null,
      docKeywords: ['thuế'],
      description:
        'Nghĩa vụ kê khai, quyết toán thuế thu nhập cá nhân, thuế doanh nghiệp và quản lý thuế. Chuyên mục đã thiết kế sẵn khe tích hợp khi nạp văn bản Luật Thuế.',
      commonIssues: [
        'Kê khai và quyết toán thuế (chưa có văn bản Luật Thuế trong kho hiện tại)',
        'Hệ thống sẽ trả trạng thái chưa đủ bằng chứng thay vì tự suy diễn',
      ],
    },
    {
      id: 'bao-hiem',
      name: 'Bảo hiểm',
      shortName: 'Bảo hiểm',
      icon: 'shield-plus',
      color: '#2DD4BF',
      emblemType: 'shield',
      questionDomain: 'LAO ĐỘNG',
      questionCategories: ['Tiền lương và bảo hiểm'],
      docKeywords: ['bảo hiểm xã hội'],
      description:
        'Chế độ bảo hiểm xã hội bắt buộc và tự nguyện, ốm đau, thai sản, hưu trí, tử tuất và mức đóng hưởng theo Luật Bảo hiểm xã hội.',
      commonIssues: [
        'Điều kiện hưởng chế độ ốm đau, thai sản và hưu trí',
        'Mức đóng, thời gian đóng bảo hiểm xã hội và hưởng BHXH một lần',
        'Quyền và trách nhiệm của người lao động, người sử dụng lao động',
      ],
    },
  ];

  // --------------------------------------------------------------------------
  // 3. 5 Showcase Videos (Honest VIDEO COMING SOON placeholders — no fake URLs)
  // --------------------------------------------------------------------------
  const VIDEOS = [
    {
      id: 'video-01',
      code: 'VIDEO 01',
      title: 'Project Introduction — Giới thiệu LEGAL AI ASSISTANT',
      zoneId: 'overview',
      duration: '02:30',
      // Đặt null khi chưa có tệp MP4 thật; thay bằng '/static/videos/video-01.mp4' khi đã ghi hình
      src: null,
      subtitleSrc: null,
      accentFrom: '#0F2544',
      accentTo: '#0284C7',
      badge: 'VIDEO COMING SOON',
      summary:
        'Tổng quan bài toán tra cứu pháp luật Việt Nam, rủi ro "ảo giác điều luật" ở LLM thuần và giải pháp kết hợp RAG + Multi-Agent + Citation Validator.',
      subtitles: [
        { time: '00:00', text: '[00:00] Chào mừng quý thầy cô và các bạn đến với dự án LEGAL AI ASSISTANT.' },
        { time: '00:20', text: '[00:20] Người dân và sinh viên thường gặp khó khăn khi phải đối chiếu nhiều văn bản luật chồng chéo.' },
        { time: '00:45', text: '[00:45] Các mô hình AI thông thường dễ bịa số Điều, Khoản hoặc dẫn văn bản đã hết hiệu lực.' },
        { time: '01:15', text: '[01:15] Kiến trúc 3 tầng của chúng tôi: RAG chuẩn cấu trúc pháp lý → LangGraph Multi-Agent → Citation Validator 6 tiêu chí.' },
        { time: '01:50', text: '[01:50] Mọi câu trả lời đều minh bạch nguồn trích dẫn và tuyệt đối không tự gán PASS khi thiếu bằng chứng.' },
      ],
    },
    {
      id: 'video-02',
      code: 'VIDEO 02',
      title: 'RAG Retrieval — Minh họa Truy xuất Văn bản Pháp luật',
      zoneId: 'rag',
      duration: '03:00',
      src: null,
      subtitleSrc: null,
      accentFrom: '#083344',
      accentTo: '#06B6D4',
      badge: 'VIDEO COMING SOON',
      summary:
        'Minh họa trực tiếp luồng User Question → Query Processing → Embedding → Qdrant Vector Search → Retrieved Legal Chunks bảo toàn Điều/Khoản/Điểm.',
      subtitles: [
        { time: '00:00', text: '[00:00] Kho tri thức RAG lưu trữ văn bản pháp luật Việt Nam kèm quản lý phiên bản dữ liệu bất biến.' },
        { time: '00:35', text: '[00:35] Bộ phân tách giữ trọn cấu trúc Phần → Chương → Mục → Điều → Khoản → Điểm.' },
        { time: '01:10', text: '[01:10] Câu hỏi người dùng được chuẩn hóa và chuyển thành vector để tìm kiếm trên Qdrant.' },
        { time: '01:50', text: '[01:50] Bộ lọc chỉ truy xuất các chunk thuộc phiên bản ACTIVE và phù hợp thời điểm hiệu lực.' },
        { time: '02:30', text: '[02:30] Kết quả trả về đầy đủ trích đoạn nguyên văn kèm metadata và điểm tương đồng.' },
      ],
    },
    {
      id: 'video-03',
      code: 'VIDEO 03',
      title: 'AI Agent — Phân tích Đa vấn đề & Tổng hợp Đa văn bản',
      zoneId: 'agent',
      duration: '03:15',
      src: null,
      subtitleSrc: null,
      accentFrom: '#172554',
      accentTo: '#2563EB',
      badge: 'VIDEO COMING SOON',
      summary:
        'Minh họa LangGraph Agent phân rã tình huống "Công ty đơn phương chấm dứt hợp đồng lao động" thành 4 nhánh pháp lý độc lập và tổng hợp đa nguồn.',
      subtitles: [
        { time: '00:00', text: '[00:00] Khi gặp câu hỏi đa khía cạnh, một lượt tìm kiếm đơn lẻ thường bỏ sót căn cứ quan trọng.' },
        { time: '00:40', text: '[00:40] Ví dụ: Công ty đơn phương chấm dứt hợp đồng lao động với người lao động.' },
        { time: '01:15', text: '[01:15] AI Agent tự động tách thành 4 nhánh: Điều kiện chấm dứt, Nghĩa vụ báo trước, Quyền lợi NLĐ, Trách nhiệm NSDLĐ.' },
        { time: '02:00', text: '[02:00] Agent truy xuất song song nhiều văn bản và tổng hợp thành câu trả lời mạch lạc theo từng khía cạnh.' },
        { time: '02:45', text: '[02:45] Nếu kiểm chứng phát hiện lỗi, vòng lặp Self-Correction sẽ tự động truy xuất lại bằng chứng.' },
      ],
    },
    {
      id: 'video-04',
      code: 'VIDEO 04',
      title: 'Citation Validator — Trung tâm Kiểm chứng Trích dẫn',
      zoneId: 'validator',
      duration: '03:30',
      src: null,
      subtitleSrc: null,
      accentFrom: '#451A03',
      accentTo: '#D97706',
      badge: 'VIDEO COMING SOON',
      summary:
        'Minh họa cơ chế trích xuất Legal Claims, đối chiếu Evidence thật trong SQLite/Qdrant, kiểm tra 6 tiêu chí và phát hiện trích dẫn sai lệch hoặc mâu thuẫn.',
      subtitles: [
        { time: '00:00', text: '[00:00] Citation Validator là chốt chặn chống ảo giác pháp lý quan trọng nhất của toàn hệ thống.' },
        { time: '00:45', text: '[00:45] Từ câu trả lời của AI, hệ thống trích xuất từng nhận định pháp lý (Legal Claim) độc lập.' },
        { time: '01:30', text: '[01:30] Đối chiếu 6 tiêu chí: tồn tại văn bản, số hiệu, Điều/Khoản, trích dẫn khớp, hỗ trợ claim và hiệu lực.' },
        { time: '02:15', text: '[02:15] Trạng thái minh bạch: PASS (đạt), FAIL (mâu thuẫn/sai), INSUFFICIENT EVIDENCE (chưa đủ bằng chứng).' },
        { time: '02:55', text: '[02:55] Nguyên tắc bất biến: Nguồn DEMO hoặc thiếu bằng chứng tuyệt đối không bao giờ được gán PASS.' },
      ],
    },
    {
      id: 'video-05',
      code: 'VIDEO 05',
      title: 'Full System Demo — Trình diễn Toàn bộ Sản phẩm',
      zoneId: 'arena',
      duration: '04:00',
      src: null,
      subtitleSrc: null,
      accentFrom: '#064E3B',
      accentTo: '#0EA5E9',
      badge: 'VIDEO COMING SOON',
      summary:
        'Trình diễn trọn vẹn hành trình người dùng: đặt câu hỏi thực tế, theo dõi 7 bước xử lý, kiểm tra trích dẫn, xem văn bản gốc và quản trị phiên bản dữ liệu.',
      subtitles: [
        { time: '00:00', text: '[00:00] Bắt đầu demo trực tiếp trên hệ thống LEGAL AI ASSISTANT kết nối FastAPI + SQLite + Qdrant.' },
        { time: '00:50', text: '[00:50] Người dùng nhập tình huống thực tế và chọn thời điểm hiệu lực cần tra cứu.' },
        { time: '01:40', text: '[01:40] Theo dõi trực quan 7 bước xử lý: Phân tích → Phân rã → Truy xuất RAG → Tổng hợp → Kiểm chứng.' },
        { time: '02:35', text: '[02:35] Mở trực tiếp văn bản pháp luật gốc ngay tại Điều/Khoản được trích dẫn để tự đối chiếu.' },
        { time: '03:25', text: '[03:25] Kết nối liền mạch giữa không gian 3D trình diễn, AI Chat Workspace và Admin Portal bảo vệ RBAC.' },
      ],
    },
  ];

  // --------------------------------------------------------------------------
  // 4. Featured Agent Decomposition Scenario (from Section 4 — Zone 03)
  // --------------------------------------------------------------------------
  const AGENT_FEATURED_SCENARIO = {
    question: 'Công ty đơn phương chấm dứt hợp đồng lao động với người lao động.',
    branches: [
      {
        id: 'branch-1',
        title: 'Điều kiện chấm dứt hợp đồng',
        query: 'căn cứ và trường hợp người sử dụng lao động được quyền đơn phương chấm dứt hợp đồng lao động',
        color: '#38BDF8',
        detail: 'Xác định các căn cứ hợp pháp cho phép doanh nghiệp đơn phương chấm dứt HĐLĐ và các trường hợp bị cấm.',
      },
      {
        id: 'branch-2',
        title: 'Nghĩa vụ thông báo',
        query: 'thời hạn báo trước khi người sử dụng lao động đơn phương chấm dứt hợp đồng lao động',
        color: '#22D3EE',
        detail: 'Kiểm tra thời hạn báo trước theo loại hợp đồng (không xác định thời hạn, xác định thời hạn, dưới 12 tháng).',
      },
      {
        id: 'branch-3',
        title: 'Quyền lợi người lao động',
        query: 'trợ cấp thôi việc thanh toán tiền lương bảo hiểm xã hội khi chấm dứt hợp đồng lao động',
        color: '#34D399',
        detail: 'Tổng hợp quyền nhận trợ cấp thôi việc, tiền lương những ngày chưa nghỉ phép, chốt sổ BHXH và bảo hiểm thất nghiệp.',
      },
      {
        id: 'branch-4',
        title: 'Trách nhiệm của người sử dụng lao động',
        query: 'trách nhiệm bồi thường khi đơn phương chấm dứt hợp đồng lao động trái pháp luật',
        color: '#FBBF24',
        detail: 'Đánh giá nghĩa vụ thanh toán đúng hạn và chế tài bồi thường nếu đơn phương chấm dứt trái pháp luật.',
      },
    ],
  };

  // --------------------------------------------------------------------------
  // 5. Demo Arena Sample Scenarios (Real legal questions for live pipeline run)
  // --------------------------------------------------------------------------
  const DEMO_SCENARIOS = [
    {
      id: 'demo-labor',
      domain: 'Lao động',
      title: 'Đơn phương chấm dứt hợp đồng lao động',
      question: 'Công ty đơn phương chấm dứt hợp đồng lao động với người lao động thì cần đáp ứng điều kiện và thời hạn báo trước nào?',
      highlight: 'Multi-Issue Agent + Kiểm chứng trích dẫn',
    },
    {
      id: 'demo-civil',
      domain: 'Hợp đồng & Dân sự',
      title: 'Giá trị pháp lý của hợp đồng miệng',
      question: 'Hợp đồng miệng có giá trị pháp lý không và khi nào hợp đồng bắt buộc phải lập thành văn bản hoặc công chứng?',
      highlight: 'RAG Vector Search + Đối chiếu Điều/Khoản',
    },
    {
      id: 'demo-traffic',
      domain: 'Giao thông',
      title: 'Quy tắc tốc độ & an toàn giao thông đường bộ',
      question: 'Quy định về tốc độ tối đa và khoảng cách an toàn của xe cơ giới khi tham gia giao thông đường bộ là gì?',
      highlight: 'Truy xuất đa văn bản (Luật TTATGT + Thông tư 74)',
    },
    {
      id: 'demo-land',
      domain: 'Đất đai & Nhà ở',
      title: 'Điều kiện chuyển nhượng quyền sử dụng đất',
      question: 'Người sử dụng đất cần đáp ứng những điều kiện gì để được chuyển nhượng quyền sử dụng đất theo Luật Đất đai?',
      highlight: '2.389 chunks Luật Đất đai + Citation Validator',
    },
    {
      id: 'demo-family',
      domain: 'Hôn nhân & Gia đình',
      title: 'Chia tài sản chung vợ chồng khi ly hôn',
      question: 'Nguyên tắc giải quyết chia tài sản chung của vợ chồng khi ly hôn được quy định như thế nào?',
      highlight: 'Luật Hôn nhân và gia đình + 6 tiêu chí kiểm chứng',
    },
  ];

  // --------------------------------------------------------------------------
  // 6. Presentation Mode Chapters (Thesis Defense Tour)
  // --------------------------------------------------------------------------
  const PRESENTATION_CHAPTERS = [
    {
      id: 'ch-1',
      index: 1,
      title: 'Toàn cảnh LEGAL AI WORLD',
      zoneId: 'overview',
      agentAnim: 'greeting',
      videoId: 'video-01',
      durationSec: 12,
      talkingPoints: [
        'Đề tài: Hệ thống trợ lý tra cứu pháp luật Việt Nam ứng dụng RAG, Multi-Agent và Citation Validator.',
        'Mục tiêu: Tra cứu ngôn ngữ tự nhiên chính xác, dẫn nguồn rõ Điều/Khoản/Điểm và chống ảo giác điều luật.',
        'Không gian 3D tương tác trực quan hóa toàn bộ kiến trúc kỹ thuật gắn với Backend FastAPI thực tế.',
      ],
    },
    {
      id: 'ch-2',
      index: 2,
      title: 'Khu vực 01 — Khám phá Pháp luật (Legal Discovery)',
      zoneId: 'discovery',
      agentAnim: 'pointing',
      videoId: 'video-01',
      durationSec: 12,
      talkingPoints: [
        'Tổ chức 11 lĩnh vực pháp luật phổ biến giúp người dân và sinh viên dễ tiếp cận.',
        'Kết nối trực tiếp với kho 20 văn bản pháp luật thật (12.679 chunks) và 269 câu hỏi kiểm thử.',
        'Minh bạch phạm vi dữ liệu: lĩnh vực nào chưa có văn bản sẽ hiển thị rõ trạng thái thay vì tự suy diễn.',
      ],
    },
    {
      id: 'ch-3',
      index: 3,
      title: 'Khu vực 02 — Kho Tri thức RAG & Qdrant',
      zoneId: 'rag',
      agentAnim: 'explaining',
      videoId: 'video-02',
      durationSec: 14,
      talkingPoints: [
        'Quy trình: User Question → Query Processing → Embedding → Qdrant Vector Search → Retrieved Legal Chunks.',
        'Chunking giữ trọn cấu trúc Phần → Chương → Mục → Điều → Khoản → Điểm và metadata phiên bản ACTIVE.',
        'Hỗ trợ lọc theo thời điểm hiệu lực pháp lý (as_of_date) và quản lý phiên bản dữ liệu bất biến.',
      ],
    },
    {
      id: 'ch-4',
      index: 4,
      title: 'Khu vực 03 — Trung tâm Xử lý AI Agent',
      zoneId: 'agent',
      agentAnim: 'explaining',
      videoId: 'video-03',
      durationSec: 14,
      talkingPoints: [
        'LangGraph Agent phân rã câu hỏi đa khía cạnh thành các vấn đề pháp lý con và truy vấn độc lập.',
        'Tình huống điển hình: Đơn phương chấm dứt HĐLĐ → tách 4 nhánh (Điều kiện, Báo trước, Quyền lợi, Trách nhiệm).',
        'Tích hợp vòng lặp Self-Correction tự động tìm lại bằng chứng khi kiểm chứng trích dẫn phát hiện thiếu sót.',
      ],
    },
    {
      id: 'ch-5',
      index: 5,
      title: 'Khu vực 04 — Kiểm chứng Trích dẫn (Citation Validator)',
      zoneId: 'validator',
      agentAnim: 'pointing',
      videoId: 'video-04',
      durationSec: 16,
      talkingPoints: [
        'Điểm nhấn cốt lõi của đồ án: AI Answer → Extract Claims → Match Evidence → Validate Citations → Result.',
        'Kiểm tra 6 tiêu chí thực tế: tồn tại văn bản, số hiệu, Điều/Khoản, khớp trích dẫn, hỗ trợ claim và hiệu lực.',
        'Trả trạng thái trung thực PASS / FAIL / INSUFFICIENT EVIDENCE — tuyệt đối không giả mạo kết quả PASS.',
      ],
    },
    {
      id: 'ch-6',
      index: 6,
      title: 'Khu vực 05 — Sân khấu Demo Arena',
      zoneId: 'arena',
      agentAnim: 'explaining',
      videoId: 'video-05',
      durationSec: 14,
      talkingPoints: [
        'Tổng hòa 3 lõi công nghệ (RAG + Agent + Citation Validator) tại một sân khấu trình diễn trực tiếp.',
        'Cho phép chạy thử câu hỏi thực tế qua API /api/chat và quan sát toàn bộ 7 bước xử lý theo thời gian thực.',
        'Chuyển đổi tức thì sang Legal AI Application Mode để hội đồng trải nghiệm giao diện tra cứu thực tế.',
      ],
    },
    {
      id: 'ch-7',
      index: 7,
      title: 'Tổng kết & Trải nghiệm Trực tiếp',
      zoneId: 'overview',
      agentAnim: 'greeting',
      videoId: 'video-05',
      durationSec: 12,
      talkingPoints: [
        'Hệ thống đã tích hợp trọn vẹn: FastAPI Backend, SQLite/PostgreSQL, Qdrant, User Portal, Admin Portal RBAC và 3D World.',
        'Kính mời Hội đồng trải nghiệm trực tiếp trên Legal AI Application Mode hoặc kiểm thử các API tại /docs.',
        'Cảm ơn quý thầy cô đã lắng nghe phần trình bày của nhóm dự án LEGAL AI ASSISTANT!',
      ],
    },
  ];

  // --------------------------------------------------------------------------
  // 7. AI Guide Quick Explanations
  // --------------------------------------------------------------------------
  const AI_GUIDE_TOPICS = {
    welcome: {
      anim: 'greeting',
      title: 'Xin chào! Tôi là Trợ lý Hướng dẫn 3D',
      text: 'Tôi sẽ dẫn bạn tham quan toàn bộ kiến trúc LEGAL AI WORLD. Lưu ý: tôi chỉ hướng dẫn trải nghiệm và giải thích công nghệ, không đưa ra kết luận pháp luật thay cho hệ thống AI thực tế.',
    },
    rag: {
      anim: 'explaining',
      title: 'Quy trình RAG trong LEGAL AI',
      text: 'RAG (Retrieval-Augmented Generation) giúp AI tra cứu trực tiếp trong kho văn bản pháp luật thật trước khi trả lời: tách câu hỏi → tạo vector Embedding → tìm trên Qdrant Vector DB → trích xuất đúng Điều/Khoản thuộc phiên bản ACTIVE.',
    },
    agent: {
      anim: 'pointing',
      title: 'Vai trò của AI Agent',
      text: 'Khi câu hỏi chứa nhiều vấn đề pháp lý (ví dụ đơn phương chấm dứt hợp đồng lao động), AI Agent sẽ chia nhỏ thành nhiều câu hỏi phụ, truy xuất song song nhiều văn bản và tổng hợp lập luận nhất quán.',
    },
    validator: {
      anim: 'explaining',
      title: 'Cơ chế Citation Validator',
      text: 'Citation Validator tách từng nhận định pháp lý từ câu trả lời và đối chiếu ngược lại văn bản gốc theo 6 tiêu chí. Chỉ khi có bằng chứng thật hỗ trợ trực tiếp mới đạt PASS; nguồn DEMO hoặc thiếu căn cứ luôn gắn INSUFFICIENT EVIDENCE / UNVERIFIED.',
    },
  };

  return {
    ZONES,
    LEGAL_DOMAINS,
    VIDEOS,
    AGENT_FEATURED_SCENARIO,
    DEMO_SCENARIOS,
    PRESENTATION_CHAPTERS,
    AI_GUIDE_TOPICS,
  };
})();
