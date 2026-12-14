// ============================================================================
// LEGAL AI WORLD (UI_02) — Structured Domain, Zone, 3D Story Video,
// HUST IT-Style Concise Definitions (with Google Ref Links) & Presentation Data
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
      subtitle: 'Toàn cảnh kiến trúc hệ thống Legal AI (RAG · Multi-Agent · Citation Validator)',
      color: '#D4AF37',
      accent: '#22D3EE',
      cameraPos: [30, 24, 30],
      target: [0, 1.8, 0],
      agentPos: [3.2, 0, 5.2],
      videoId: 'video-01',
      guideSpeech:
        'Hệ thống áp dụng kiến trúc 3 tầng: RAG truy xuất điều luật gốc trên Qdrant → LangGraph Agent phân rã câu hỏi đa vấn đề → Citation Validator kiểm chứng trích dẫn theo 6 tiêu chí. Chọn bất kỳ phân khu nào để xem chi tiết.',
      googleUrl: 'https://www.google.com/search?q=RAG+Multi-Agent+Citation+Validation+LLM+architecture',
      googleLabel: 'Tra cứu kiến trúc RAG + Multi-Agent trên Google',
    },
    discovery: {
      id: 'discovery',
      code: 'KHU VỰC 01',
      name: 'Legal Discovery',
      viTitle: 'Quảng trường Khám phá Pháp luật',
      subtitle: '11 lĩnh vực pháp luật với mô hình 3D trực quan & kho dữ liệu thật',
      color: '#38BDF8',
      accent: '#0EA5E9',
      position: [-15, 0, -10],
      cameraPos: [-24, 13.5, 2],
      target: [-15, 1.5, -10],
      agentPos: [-9.8, 0, -6.5],
      videoId: 'video-01',
      guideSpeech:
        'Legal Discovery ánh xạ 11 nhóm lĩnh vực pháp luật phổ biến vào kho văn bản chuẩn hóa và ngân hàng câu hỏi kiểm thử, giúp phân loại miền ngữ nghĩa (domain routing) chính xác trước khi truy xuất.',
      googleUrl: 'https://www.google.com/search?q=Domain+routing+classification+Legal+AI+NLP',
      googleLabel: 'Tìm hiểu Domain Routing trong Legal AI trên Google',
    },
    rag: {
      id: 'rag',
      code: 'KHU VỰC 02',
      name: 'RAG Library',
      viTitle: 'Thư viện Tri thức Pháp luật & Qdrant',
      subtitle: 'Chunking cấu trúc Điều/Khoản/Điểm & Vector Search trên Qdrant',
      color: '#22D3EE',
      accent: '#06B6D4',
      position: [15, 0, -10],
      cameraPos: [25, 12.5, 1.5],
      target: [15, 2.2, -10],
      agentPos: [10.2, 0, -6.5],
      videoId: 'video-02',
      guideSpeech:
        'RAG (Retrieval-Augmented Generation) tách văn bản theo cấu trúc Điều/Khoản/Điểm, mã hóa vector embedding vào Qdrant và truy xuất top-k đoạn luật thuộc phiên bản ACTIVE để cấp ngữ cảnh chính xác cho LLM.',
      googleUrl: 'https://www.google.com/search?q=Retrieval+Augmented+Generation+RAG+Qdrant+vector+search',
      googleLabel: 'Tìm hiểu chuẩn kỹ thuật RAG & Qdrant trên Google',
    },
    agent: {
      id: 'agent',
      code: 'KHU VỰC 03',
      name: 'AI Agent Center',
      viTitle: 'Trung tâm Xử lý Trí tuệ Nhân tạo',
      subtitle: 'LangGraph Multi-Agent phân rã câu hỏi & tổng hợp đa văn bản',
      color: '#60A5FA',
      accent: '#3B82F6',
      position: [15, 0, 12],
      cameraPos: [24.5, 12.5, 22.5],
      target: [15, 2.2, 12],
      agentPos: [10.0, 0, 8.8],
      videoId: 'video-03',
      guideSpeech:
        'AI Agent điều phối pipeline bằng đồ thị trạng thái (LangGraph): phân rã câu hỏi đa vấn đề thành các sub-query độc lập, truy xuất song song đa văn bản và chạy vòng lặp Self-Correction khi thiếu bằng chứng.',
      googleUrl: 'https://www.google.com/search?q=LangGraph+AI+Agent+Query+Decomposition+Self-Correction',
      googleLabel: 'Tìm hiểu LangGraph AI Agent trên Google',
    },
    validator: {
      id: 'validator',
      code: 'KHU VỰC 04',
      name: 'Citation Validator',
      viTitle: 'Trung tâm Kiểm chứng Trích dẫn Pháp luật',
      subtitle: 'Đối chiếu Claim & Evidence theo 6 tiêu chí — Chống ảo giác điều luật',
      color: '#F59E0B',
      accent: '#D4AF37',
      position: [-15, 0, 12],
      cameraPos: [-24.5, 12.5, 22.5],
      target: [-15, 2.2, 12],
      agentPos: [-10.0, 0, 8.8],
      videoId: 'video-04',
      guideSpeech:
        'Citation Validator là công cụ tự động kiểm tra độ chính xác của trích dẫn pháp lý bằng cách tách từng nhận định trong câu trả lời và đối chiếu với văn bản pháp luật gốc theo 6 tiêu chí. Chỉ đánh giá PASS khi có bằng chứng trực tiếp hỗ trợ; nếu thiếu căn cứ hoặc sử dụng nguồn DEMO, kết quả là INSUFFICIENT EVIDENCE / UNVERIFIED.',
      googleUrl: 'https://www.google.com/search?q=Citation+Validation+Fact+Verification+LLM+hallucination+legal+AI',
      googleLabel: 'Tìm hiểu Citation Verification trong AI trên Google',
    },
    arena: {
      id: 'arena',
      code: 'KHU VỰC 05',
      name: 'Demo Arena',
      viTitle: 'Sân khấu Trình diễn Hệ thống',
      subtitle: 'Chạy thực tế toàn bộ pipeline 7 bước RAG → Agent → Citation Validator',
      color: '#34D399',
      accent: '#22D3EE',
      position: [0, 0, -18],
      cameraPos: [0, 13.5, -4],
      target: [0, 2.4, -18],
      agentPos: [4.2, 0, -13.5],
      videoId: 'video-05',
      guideSpeech:
        'Demo Arena tổng hợp trọn vẹn pipeline end-to-end: nhận câu hỏi đầu vào bất kỳ, thực thi 7 bước xử lý thực tế, hiển thị bằng chứng gốc và chấm trạng thái xác minh minh bạch.',
      googleUrl: 'https://www.google.com/search?q=End+to+end+RAG+Agent+evaluation+pipeline+FastAPI',
      googleLabel: 'Tìm hiểu kiến trúc End-to-End RAG Pipeline trên Google',
    },
  };

  // --------------------------------------------------------------------------
  // 2. 11 Legal Discovery Domains
  // --------------------------------------------------------------------------
  const LEGAL_DOMAINS = [
    {
      id: 'lao-dong',
      name: 'Lao động',
      shortName: 'Lao động',
      icon: 'briefcase',
      color: '#38BDF8',
      emblemType: 'worker',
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
      emblemType: 'house_land',
      questionDomain: 'DÂN SỰ',
      questionCategories: ['Đất đai', 'Nhà ở'],
      docKeywords: ['đất đai', 'nhà ở'],
      description:
        'Quyền sử dụng đất, cấp sổ đỏ, chuyển nhượng, sở hữu và giao dịch mua bán, cho thuê nhà ở.',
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
      emblemType: 'family',
      questionDomain: 'DÂN SỰ',
      questionCategories: ['Hôn nhân và gia đình'],
      docKeywords: ['hôn nhân và gia đình'],
      description:
        'Điều kiện kết hôn, tài sản chung — tài sản riêng vợ chồng, ly hôn, quyền nuôi con và cấp dưỡng.',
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
      emblemType: 'inheritance',
      questionDomain: 'DÂN SỰ',
      questionCategories: ['Thừa kế'],
      docKeywords: ['dân sự', 'tố tụng dân sự'],
      description:
        'Di chúc hợp pháp, hàng thừa kế theo pháp luật, người thừa kế không phụ thuộc nội dung di chúc và chia di sản.',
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
      emblemType: 'traffic_light',
      questionDomain: 'GIAO THÔNG',
      docKeywords: ['giao thông', 'đường bộ', 'tốc độ', 'tải trọng', 'bến xe'],
      description:
        'Quy tắc giao thông đường bộ, giấy phép lái xe, tốc độ, khoảng cách an toàn và xử phạt vi phạm hành chính.',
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
      emblemType: 'contract_pen',
      questionDomain: 'DÂN SỰ',
      questionCategories: ['Hợp đồng', 'Vay nợ', 'Bồi thường thiệt hại'],
      docKeywords: ['dân sự', 'biện pháp bảo đảm', 'sở hữu trí tuệ'],
      description:
        'Giao kết và thực hiện hợp đồng dân sự, vay tài sản, biện pháp bảo đảm và bồi thường thiệt hại ngoài hợp đồng.',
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
      emblemType: 'business_office',
      questionDomain: null,
      docKeywords: ['sở hữu trí tuệ', 'doanh nghiệp', 'thương mại'],
      description:
        'Hoạt động kinh doanh, sở hữu trí tuệ thương mại và quản trị doanh nghiệp.',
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
      emblemType: 'admin_docs',
      questionDomain: 'GIÁO DỤC',
      docKeywords: ['giáo dục', 'tuyển sinh', 'đào tạo', 'nghị quyết', 'nghị định'],
      description:
        'Hồ sơ hành chính, căn cước công dân, quy chế giáo dục — đào tạo và văn bản hướng dẫn thi hành.',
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
      emblemType: 'justice_gavel',
      questionDomain: null,
      docKeywords: ['tố tụng'],
      description:
        'Trình tự, thủ tục khởi kiện, giải quyết vụ án tại Tòa án (hiện có Bộ luật Tố tụng dân sự; phần Hình sự sẵn sàng mở rộng).',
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
      emblemType: 'tax_calc',
      questionDomain: null,
      docKeywords: ['thuế'],
      description:
        'Nghĩa vụ kê khai, quyết toán thuế thu nhập cá nhân, thuế doanh nghiệp và quản lý thuế.',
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
      emblemType: 'insurance_umbrella',
      questionDomain: 'LAO ĐỘNG',
      questionCategories: ['Tiền lương và bảo hiểm'],
      docKeywords: ['bảo hiểm xã hội'],
      description:
        'Bảo hiểm xã hội bắt buộc và tự nguyện, ốm đau, thai sản, hưu trí, tử tuất theo Luật Bảo hiểm xã hội.',
      commonIssues: [
        'Điều kiện hưởng chế độ ốm đau, thai sản và hưu trí',
        'Mức đóng, thời gian đóng bảo hiểm xã hội và hưởng BHXH một lần',
        'Quyền và trách nhiệm của người lao động, người sử dụng lao động',
      ],
    },
  ];

  // --------------------------------------------------------------------------
  // 3. 5 Interactive 3D Character Story Videos (Inspired by nlm storytelling)
  // --------------------------------------------------------------------------
  const VIDEOS = [
    {
      id: 'video-01',
      code: 'CHƯƠNG 01',
      title: 'Câu chuyện của Minh — Bài toán Tra cứu Luật & Kiến trúc LEGAL AI',
      zoneId: 'overview',
      duration: '01:40',
      src: null,
      accentFrom: '#081A3E',
      accentTo: '#0284C7',
      characterName: 'Sinh viên Minh (ĐHBK) & Trợ lý AI 3D',
      storyTheme: 'intro_story',
      summary:
        'Theo chân Minh — sinh viên Bách Khoa cần tra cứu quy định pháp luật giữa hàng nghìn trang văn bản chồng chéo — và cách kiến trúc 3 tầng RAG + Agent + Citation Validator giải quyết bài toán.',
      scenes: [
        {
          time: '00:00',
          title: 'Cảnh 1 · Bối cảnh thực tế',
          speaker: 'Minh (SV Bách Khoa)',
          caption: 'Minh đối mặt hàng chục Bộ luật, Nghị định và Thông tư sửa đổi. Tra cứu thủ công tốn hàng giờ và rất dễ nhầm văn bản hết hiệu lực.',
          camera: [8.5, 4.8, 9.5],
          mood: 'problem',
        },
        {
          time: '00:25',
          title: 'Cảnh 2 · Rủi ro ảo giác của LLM thuần',
          speaker: 'AI LegalBot 3D',
          caption: 'Nếu chỉ hỏi LLM thông thường không có kho văn bản gốc, mô hình dễ tự bịa số Điều/Khoản nghe rất hợp lý nhưng sai sự thật.',
          camera: [0, 5.2, 10.5],
          mood: 'warning',
        },
        {
          time: '00:50',
          title: 'Cảnh 3 · Kiến trúc 3 tầng ra đời',
          speaker: 'AI LegalBot 3D',
          caption: 'LEGAL AI ASSISTANT tách bạch 3 lớp: RAG truy xuất văn bản thật → LangGraph Agent phân rã câu hỏi → Citation Validator kiểm chứng 6 tiêu chí.',
          camera: [-7.5, 5.5, 8.8],
          mood: 'solution',
        },
        {
          time: '01:15',
          title: 'Cảnh 4 · Kết quả minh bạch cho Minh',
          speaker: 'Minh (SV Bách Khoa)',
          caption: 'Chỉ sau vài giây, Minh nhận được câu trả lời chuẩn 5 phần kèm trích đoạn nguyên văn Điều/Khoản và nhãn xác minh rõ ràng!',
          camera: [4.2, 4.0, 8.5],
          mood: 'success',
        },
      ],
    },
    {
      id: 'video-02',
      code: 'CHƯƠNG 02',
      title: 'Câu chuyện của Anh Nam — Hành trình Vector Search trong RAG Library',
      zoneId: 'rag',
      duration: '01:45',
      src: null,
      accentFrom: '#062C43',
      accentTo: '#06B6D4',
      characterName: 'Anh Nam (Người dân) & Khối Qdrant 3D',
      storyTheme: 'rag_story',
      summary:
        'Anh Nam cần hỏi điều kiện chuyển nhượng sổ đỏ. Xem câu hỏi tiếng Việt biến thành vector ánh sáng, xuyên qua 12.679 chunks trên Qdrant để lấy đúng Điều luật ACTIVE.',
      scenes: [
        {
          time: '00:00',
          title: 'Cảnh 1 · Câu hỏi chuyển nhượng đất',
          speaker: 'Anh Nam',
          caption: 'Anh Nam cầm Giấy chứng nhận QSDĐ và đặt câu hỏi: "Đất gia đình tôi cần đủ điều kiện gì để được chuyển nhượng hợp pháp?"',
          camera: [7.8, 4.5, 9.2],
          mood: 'problem',
        },
        {
          time: '00:25',
          title: 'Cảnh 2 · Chunking theo cấu trúc pháp lý',
          speaker: 'Hệ thống RAG Pipeline',
          caption: '20 văn bản pháp luật gốc được tách chuẩn Phần → Chương → Mục → Điều → Khoản → Điểm thành 12.679 chunks bảo toàn 100% nguyên văn.',
          camera: [0, 5.5, 9.8],
          mood: 'process',
        },
        {
          time: '00:55',
          title: 'Cảnh 3 · Embedding & Qdrant Vector Search',
          speaker: 'Khối Qdrant 3D',
          caption: 'Câu hỏi được mã hóa thành vector ngữ nghĩa và đối chiếu trong không gian Qdrant, tự động lọc đúng phiên bản ACTIVE còn hiệu lực.',
          camera: [-6.5, 4.8, 8.8],
          mood: 'solution',
        },
        {
          time: '01:20',
          title: 'Cảnh 4 · Trích xuất đúng Điều luật Luật Đất đai',
          speaker: 'Anh Nam',
          caption: 'Hệ thống trả về đúng trích đoạn Luật Đất đai kèm metadata số hiệu, hiệu lực và điểm tương đồng giúp Anh Nam đối chiếu trực tiếp.',
          camera: [4.5, 4.2, 8.2],
          mood: 'success',
        },
      ],
    },
    {
      id: 'video-03',
      code: 'CHƯƠNG 03',
      title: 'Câu chuyện của Chị Lan — AI Agent phân rã vụ việc Lao động phức tạp',
      zoneId: 'agent',
      duration: '01:50',
      src: null,
      accentFrom: '#10205A',
      accentTo: '#2563EB',
      characterName: 'Chị Lan (Nhân sự) & LangGraph Agent 3D',
      storyTheme: 'agent_story',
      summary:
        'Chị Lan bị doanh nghiệp thông báo đơn phương chấm dứt hợp đồng lao động. Xem AI Agent phân rã vụ việc thành 4 nhánh pháp lý độc lập và tổng hợp đa văn bản.',
      scenes: [
        {
          time: '00:00',
          title: 'Cảnh 1 · Tình huống đa vấn đề',
          speaker: 'Chị Lan',
          caption: 'Công ty bất ngờ thông báo chấm dứt hợp đồng lao động với Chị Lan. Câu hỏi liên quan đồng thời tới điều kiện, báo trước, trợ cấp và bồi thường.',
          camera: [8.0, 4.5, 9.5],
          mood: 'problem',
        },
        {
          time: '00:28',
          title: 'Cảnh 2 · LangGraph phân rã thành 4 nhánh',
          speaker: 'LangGraph Agent 3D',
          caption: 'Lõi AI Agent kích hoạt 4 nút mạng: (1) Điều kiện chấm dứt, (2) Thời hạn báo trước, (3) Quyền lợi NLĐ, (4) Trách nhiệm NSDLĐ.',
          camera: [0, 6.0, 10.2],
          mood: 'process',
        },
        {
          time: '00:58',
          title: 'Cảnh 3 · Truy xuất song song đa văn bản',
          speaker: 'LangGraph Agent 3D',
          caption: 'Mỗi nhánh tạo một sub-query chuyên biệt để truy xuất song song trên Bộ luật Lao động, Luật BHXH và Bộ luật Tố tụng dân sự.',
          camera: [-7.2, 5.0, 8.5],
          mood: 'solution',
        },
        {
          time: '01:25',
          title: 'Cảnh 4 · Tổng hợp mạch lạc & Self-Correction',
          speaker: 'Chị Lan',
          caption: 'Các mảnh bằng chứng được tổng hợp thành câu trả lời đầy đủ 4 khía cạnh. Nếu thiếu chứng cứ, Agent tự kích hoạt vòng lặp tìm lại.',
          camera: [4.0, 4.0, 8.6],
          mood: 'success',
        },
      ],
    },
    {
      id: 'video-04',
      code: 'CHƯƠNG 04',
      title: 'Câu chuyện của Kỹ sư An — Chốt chặn Citation Validator 6 tiêu chí',
      zoneId: 'validator',
      duration: '01:55',
      src: null,
      accentFrom: '#3B1A06',
      accentTo: '#D97706',
      characterName: 'Kỹ sư An & Khiên Citation Validator 3D',
      storyTheme: 'validator_story',
      summary:
        'Kỹ sư kiểm thử An đưa 2 nhận định (1 đúng luật, 1 sai lệch phủ định) qua cỗ máy Citation Validator 3D để chứng minh khả năng chặn đứng trích dẫn giả.',
      scenes: [
        {
          time: '00:00',
          title: 'Cảnh 1 · Tách từng Legal Claim',
          speaker: 'Kỹ sư An',
          caption: 'Trước khi hiển thị cho người dùng, mọi câu trả lời AI đều bị tách thành từng nhận định pháp lý (Legal Claim) độc lập.',
          camera: [7.5, 4.6, 9.2],
          mood: 'process',
        },
        {
          time: '00:30',
          title: 'Cảnh 2 · Quét đối chiếu 6 tiêu chí',
          speaker: 'Citation Validator 3D',
          caption: 'Tia laser kiểm chứng 6 tiêu chí: Tồn tại văn bản, Số hiệu, Điều/Khoản, Khớp trích đoạn, Hỗ trợ Claim và Hiệu lực pháp lý.',
          camera: [0, 5.2, 9.6],
          mood: 'solution',
        },
        {
          time: '01:00',
          title: 'Cảnh 3 · Bắt lỗi mâu thuẫn (FAIL)',
          speaker: 'Citation Validator 3D',
          caption: 'Khi Claim nói "được phép" nhưng luật gốc ghi "nghiêm cấm", lá chắn lập tức bật báo đỏ FAIL và chặn câu trả lời sai!',
          camera: [-6.8, 4.5, 8.8],
          mood: 'warning',
        },
        {
          time: '01:28',
          title: 'Cảnh 4 · Minh bạch PASS vs UNVERIFIED',
          speaker: 'Kỹ sư An',
          caption: 'Chỉ khi có bằng chứng thật hỗ trợ trực tiếp mới đạt PASS; nguồn DEMO hoặc thiếu căn cứ luôn gắn INSUFFICIENT EVIDENCE / UNVERIFIED.',
          camera: [4.2, 4.2, 8.5],
          mood: 'success',
        },
      ],
    },
    {
      id: 'video-05',
      code: 'CHƯƠNG 05',
      title: 'Sân khấu Bảo vệ Đồ án — Toàn cảnh Sản phẩm LEGAL AI ASSISTANT',
      zoneId: 'arena',
      duration: '01:45',
      src: null,
      accentFrom: '#053B38',
      accentTo: '#0EA5E9',
      characterName: 'Nhóm Đồ án & Hội đồng Thẩm định 3D',
      storyTheme: 'arena_story',
      summary:
        'Trải nghiệm trọn vẹn buổi trình diễn sản phẩm: từ không gian 3D tương tác, AI Chat Workspace phong cách ChatGPT, Admin Portal đo độ chính xác đến Swagger API.',
      scenes: [
        {
          time: '00:00',
          title: 'Cảnh 1 · Khai mạc trên Demo Arena 3D',
          speaker: 'Người thuyết trình 3D',
          caption: 'Chào mừng Hội đồng đến với LEGAL AI ASSISTANT — nền tảng tra cứu pháp luật Việt Nam kết hợp RAG, Multi-Agent và Citation Validator.',
          camera: [8.2, 5.0, 9.8],
          mood: 'solution',
        },
        {
          time: '00:28',
          title: 'Cảnh 2 · Chạy thực tế 7 bước xử lý',
          speaker: 'AI LegalBot 3D',
          caption: 'Người kiểm thử có thể nhập bất kỳ câu hỏi pháp luật nào; toàn bộ 7 bước từ phân tích đến kiểm chứng trích dẫn chạy theo thời gian thực.',
          camera: [0, 5.6, 10.0],
          mood: 'process',
        },
        {
          time: '00:55',
          title: 'Cảnh 3 · Quản trị & Đo độ chính xác dự án',
          speaker: 'Admin Command Center',
          caption: 'Cổng Admin theo dõi độ chính xác trích dẫn (Precision), độ phủ kho văn bản, phiên bản dữ liệu bất biến và kiểm thử tự động.',
          camera: [-7.0, 4.8, 9.0],
          mood: 'solution',
        },
        {
          time: '01:20',
          title: 'Cảnh 4 · Sẵn sàng ứng dụng thực tiễn',
          speaker: 'Người thuyết trình 3D',
          caption: 'Sản phẩm kết nối liền mạch FastAPI, 20 văn bản luật thật (12.679 chunks) và giao diện Galaxy hiện đại — sẵn sàng cho trải nghiệm trực tiếp!',
          camera: [3.8, 4.2, 8.8],
          mood: 'success',
        },
      ],
    },
  ];

  // --------------------------------------------------------------------------
  // 4. Featured Agent Decomposition Scenario
  // --------------------------------------------------------------------------
  const AGENT_FEATURED_SCENARIO = {
    question: 'Công ty đơn phương chấm dứt hợp đồng lao động với người lao động.',
    branches: [
      {
        id: 'branch-1',
        title: 'Điều kiện chấm dứt hợp đồng',
        query: 'căn cứ người sử dụng lao động được quyền đơn phương chấm dứt hợp đồng lao động',
        color: '#38BDF8',
        detail: 'Xác định các căn cứ hợp pháp và các trường hợp pháp luật cấm đơn phương chấm dứt.',
      },
      {
        id: 'branch-2',
        title: 'Nghĩa vụ thông báo',
        query: 'thời hạn báo trước khi người sử dụng lao động đơn phương chấm dứt hợp đồng lao động',
        color: '#22D3EE',
        detail: 'Kiểm tra số ngày báo trước theo từng loại hợp đồng lao động.',
      },
      {
        id: 'branch-3',
        title: 'Quyền lợi người lao động',
        query: 'trợ cấp thôi việc thanh toán tiền lương bảo hiểm xã hội khi chấm dứt hợp đồng lao động',
        color: '#34D399',
        detail: 'Tổng hợp trợ cấp thôi việc, phép năm chưa nghỉ, chốt sổ BHXH và BHTN.',
      },
      {
        id: 'branch-4',
        title: 'Trách nhiệm người sử dụng lao động',
        query: 'trách nhiệm bồi thường khi đơn phương chấm dứt hợp đồng lao động trái pháp luật',
        color: '#FBBF24',
        detail: 'Nghĩa vụ thanh toán đúng hạn và chế tài bồi thường nếu chấm dứt trái luật.',
      },
    ],
  };

  // --------------------------------------------------------------------------
  // 5. Demo Arena Sample Scenarios (Only for Arena quick demo)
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
  ];

  // --------------------------------------------------------------------------
  // 6. Presentation Mode Chapters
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
        'Bài toán: Tra cứu pháp luật Việt Nam ngôn ngữ tự nhiên với yêu cầu trích dẫn đúng Điều/Khoản/Điểm và không ảo giác.',
        'Kiến trúc 3 lớp: RAG chuẩn cấu trúc pháp lý → LangGraph Multi-Agent → Citation Validator 6 tiêu chí.',
        'Tích hợp trọn vẹn trên FastAPI Backend, 20 văn bản luật thật (12.679 chunks) và giao diện 3D tương tác.',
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
        '11 mô hình 3D trực quan đại diện cho 11 lĩnh vực pháp luật phổ biến giúp định tuyến ngữ nghĩa (Domain Routing).',
        'Liên kết trực tiếp với 20 văn bản pháp luật thật và 269 câu hỏi benchmark.',
        'Minh bạch độ phủ dữ liệu: không tự bịa điều luật cho lĩnh vực chưa nạp văn bản.',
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
        'Pipeline: Query Processing → Embedding → Qdrant Vector Search → Top-k Legal Chunks.',
        'Chunking bảo toàn cấu trúc Phần → Chương → Mục → Điều → Khoản → Điểm kèm phiên bản ACTIVE.',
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
        'LangGraph Agent phân rã câu hỏi phức tạp thành các sub-query độc lập để truy xuất song song đa văn bản.',
        'Hỗ trợ người kiểm thử nhập bất kỳ tình huống pháp lý nào và quan sát cây phân rã trực tiếp.',
        'Vòng lặp Self-Correction tự động truy xuất bổ sung nếu Citation Validator báo lỗi.',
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
        'Tách từng nhận định (Legal Claim) và đối chiếu trực tiếp văn bản pháp luật gốc theo 6 tiêu chí.',
        'Chỉ đánh giá PASS khi có bằng chứng trực tiếp hỗ trợ; nguồn DEMO hoặc thiếu căn cứ trả INSUFFICIENT EVIDENCE / UNVERIFIED.',
        'Phát hiện mâu thuẫn phủ định (FAIL) để chặn triệt để tình trạng AI bịa đặt quy định.',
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
        'Trình diễn hợp nhất 3 lõi RAG + Agent + Citation Validator theo thời gian thực.',
        'Xem 5 video câu chuyện 3D có nhân vật cụ thể minh họa từng thành phần hệ thống.',
        'Chuyển tức thì sang Legal AI App (giao diện Chatbot Galaxy) để Hội đồng nhập câu hỏi kiểm thử trực tiếp.',
      ],
    },
    {
      id: 'ch-7',
      index: 7,
      title: 'Tổng kết & Kiểm thử Trực tiếp',
      zoneId: 'overview',
      agentAnim: 'greeting',
      videoId: 'video-05',
      durationSec: 12,
      talkingPoints: [
        'Đầy đủ hệ sinh thái: 3D Interactive World, User Chatbot Galaxy, Admin Command Center đo độ chính xác và Swagger API.',
        'Mời Hội đồng nhập câu hỏi kiểm thử trực tiếp trên Legal AI App hoặc trải nghiệm API tại Swagger.',
        'Cảm ơn quý thầy cô đã theo dõi phần bảo vệ đồ án LEGAL AI ASSISTANT!',
      ],
    },
  ];

  // --------------------------------------------------------------------------
  // 7. HUST IT-Engineering Concise Definitions + Real Google Ref Links
  // --------------------------------------------------------------------------
  const AI_GUIDE_TOPICS = {
    welcome: {
      key: 'welcome',
      anim: 'greeting',
      title: 'Tổng quan Kiến trúc LEGAL AI',
      text: 'Hệ thống kết hợp 3 lõi: RAG (truy xuất điều luật gốc trên Qdrant), AI Agent (LangGraph phân rã đa vấn đề) và Citation Validator (kiểm chứng trích dẫn 6 tiêu chí). Thiết kế hướng tới độ chính xác cao và chống ảo giác (hallucination).',
      googleUrl: 'https://www.google.com/search?q=RAG+Agent+Citation+Verification+architecture+NLP',
      googleLabel: 'Xem giải thích kiến trúc RAG + Agent trên Google',
    },
    rag: {
      key: 'rag',
      anim: 'explaining',
      title: 'Định nghĩa RAG (Retrieval-Augmented Generation)',
      text: 'RAG là kỹ thuật kết hợp truy xuất thông tin (Retrieval) với sinh ngôn ngữ (Generation). Hệ thống tách văn bản luật thành các chunk theo Điều/Khoản, nhúng thành vector (Embedding) vào Qdrant để tìm top-k đoạn liên quan nhất làm ngữ cảnh đầu vào cho LLM, giảm thiểu bịa đặt thông tin.',
      googleUrl: 'https://www.google.com/search?q=Retrieval+Augmented+Generation+RAG+l%C3%A0+g%C3%AC',
      googleLabel: 'Xem giải thích thực tế về RAG trên Google',
    },
    agent: {
      key: 'agent',
      anim: 'pointing',
      title: 'Định nghĩa AI Agent (Multi-Step Orchestrator)',
      text: 'AI Agent là bộ điều phối tự chủ (xây dựng bằng LangGraph) có khả năng phân tích câu hỏi phức tạp, tách thành các vấn đề pháp lý con (Query Decomposition), gọi công cụ truy xuất song song đa văn bản và tự hiệu chỉnh (Self-Correction) khi kết quả kiểm chứng chưa đạt.',
      googleUrl: 'https://www.google.com/search?q=AI+Agent+LangGraph+Query+Decomposition+l%C3%A0+g%C3%AC',
      googleLabel: 'Xem giải thích thực tế về AI Agent trên Google',
    },
    validator: {
      key: 'validator',
      anim: 'explaining',
      title: 'Cơ chế Citation Validator',
      text: 'Citation Validator là công cụ tự động kiểm tra độ chính xác của trích dẫn pháp lý bằng cách tách từng nhận định trong câu trả lời và đối chiếu với văn bản pháp luật gốc theo 6 tiêu chí. Chỉ đánh giá PASS khi có bằng chứng trực tiếp hỗ trợ; nếu thiếu căn cứ hoặc sử dụng nguồn DEMO, kết quả là INSUFFICIENT EVIDENCE / UNVERIFIED.',
      googleUrl: 'https://www.google.com/search?q=Citation+Validation+Fact+Checking+LLM+RAG+l%C3%A0+g%C3%AC',
      googleLabel: 'Xem giải thích thực tế về Citation Validator trên Google',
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
