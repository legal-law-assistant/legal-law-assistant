export type ZoneId = 'overview' | 'discovery' | 'rag' | 'agent' | 'validator' | 'arena';

export type AgentAnimationState = 'idle' | 'greeting' | 'pointing' | 'walking' | 'explaining';

export type VideoId = 'video-01' | 'video-02' | 'video-03' | 'video-04' | 'video-05' | 'video-06';

export interface ZoneConfig {
  id: ZoneId;
  code: string;
  name: string;
  viTitle: string;
  subtitle: string;
  color: string;
  accent: string;
  position: [number, number, number];
  cameraPos: [number, number, number];
  target: [number, number, number];
  agentPos: [number, number, number];
  videoId: VideoId;
  guideSpeech: string;
}

export interface LegalDomainItem {
  id: string;
  name: string;
  shortName: string;
  color: string;
  emblemType:
    | 'worker'
    | 'house_land'
    | 'family'
    | 'inheritance'
    | 'traffic_light'
    | 'contract_pen'
    | 'business_office'
    | 'education_cap'
    | 'admin_docs'
    | 'justice_gavel'
    | 'tax_calc'
    | 'insurance_umbrella';
  questionDomain: string | null;
  questionCategories?: string[];
  supabaseDomains?: string[];
  docKeywords: string[];
  excludeDocKeywords?: string[];
  description: string;
  commonIssues: string[];
  corpusNote: string;
}

export interface VideoSubtitleBeat {
  time: string;
  title: string;
  speaker: string;
  caption: string;
}

export interface VideoShowcaseItem {
  id: VideoId;
  code: string;
  title: string;
  subtitle: string;
  zoneId: ZoneId;
  duration: string;
  videoSrc: string | null; // Strictly null when no actual MP4 asset exists (never use fake paths)
  accentFrom: string;
  accentTo: string;
  badge: string;
  summary: string;
  beats: VideoSubtitleBeat[];
}

export interface PresentationChapter {
  id: string;
  index: number;
  title: string;
  zoneId: ZoneId;
  agentAnim: AgentAnimationState;
  videoId: VideoId;
  durationSec: number;
  talkingPoints: string[];
}

export const ZONES: Record<ZoneId, ZoneConfig> = {
  overview: {
    id: 'overview',
    code: 'TRUNG TÂM',
    name: 'Legal AI Citadel',
    viTitle: 'Biểu tượng Trung tâm Pháp luật Việt Nam',
    subtitle: 'Toàn cảnh kiến trúc hệ thống Legal AI (RAG · Multi-Agent · Citation Validator)',
    color: '#D4AF37',
    accent: '#22D3EE',
    position: [0, 0, 0],
    cameraPos: [30, 23, 30],
    target: [0, 2, 0],
    agentPos: [3.2, 0, 5.2],
    videoId: 'video-01',
    guideSpeech:
      'Chào mừng đến với LEGAL AI WORLD! Từ Quảng trường Trung tâm, bạn có thể khám phá 5 phân khu công nghệ: 11 lĩnh vực pháp luật (Zone 01), Thư viện RAG & Supabase pgvector (Zone 02), Trung tâm AI Agent (Zone 03), Kiểm chứng Trích dẫn (Zone 04) và Sân khấu Demo Arena (Zone 05).',
  },
  discovery: {
    id: 'discovery',
    code: 'KHU VỰC 01',
    name: 'Legal Discovery',
    viTitle: 'Quảng trường Khám phá Pháp luật',
    subtitle: '11 lĩnh vực pháp luật liên kết trực tiếp 67 văn bản thật & 269 câu hỏi mẫu',
    color: '#2563EB',
    accent: '#22D3EE',
    position: [-15, 0, -9],
    cameraPos: [-25, 13.5, 3],
    target: [-15, 1.5, -9],
    agentPos: [-9.8, 0, -5.8],
    videoId: 'video-01',
    guideSpeech:
      'Đây là Khu vực 01 – Legal Discovery với 11 mô hình 3D đại diện cho 11 lĩnh vực pháp luật. Nhấn vào từng bục để xem giới thiệu, câu hỏi mẫu từ bộ dữ liệu thật và độ phủ văn bản hiện có trong hệ thống.',
  },
  rag: {
    id: 'rag',
    code: 'KHU VỰC 02',
    name: 'RAG Library',
    viTitle: 'Thư viện Văn bản Pháp luật 3D & Supabase pgvector',
    subtitle: 'User Question → Query Processing → Embedding → Supabase Vector / FTS → Legal Chunks',
    color: '#22D3EE',
    accent: '#3B82F6',
    position: [15, 0, -9],
    cameraPos: [25, 12.5, 2],
    target: [15, 2.2, -9],
    agentPos: [10.2, 0, -5.8],
    videoId: 'video-02',
    guideSpeech:
      'RAG Library lưu trữ văn bản pháp luật được tách chuẩn theo cấu trúc Điều/Khoản/Điểm. Khi nhận câu hỏi, hệ thống tạo vector Embedding, tìm kiếm ngữ nghĩa & toàn văn trên Supabase pgvector/FTS và trả về các Legal Chunks kèm metadata đầy đủ.',
  },
  agent: {
    id: 'agent',
    code: 'KHU VỰC 03',
    name: 'AI Agent Center',
    viTitle: 'Trung tâm Xử lý Trí tuệ Nhân tạo',
    subtitle: 'Phân tích câu hỏi đa vấn đề, phân rã nhiệm vụ & tổng hợp đa văn bản',
    color: '#38BDF8',
    accent: '#D4AF37',
    position: [15, 0, 11],
    cameraPos: [24.5, 12.5, 21.5],
    target: [15, 2.2, 11],
    agentPos: [10.0, 0, 7.8],
    videoId: 'video-03',
    guideSpeech:
      'Tại AI Agent Center, LangGraph Agent phân tích câu hỏi phức tạp thành nhiều vấn đề pháp lý con (như điều kiện chấm dứt hợp đồng, nghĩa vụ báo trước, quyền lợi NLĐ, trách nhiệm NSDLĐ) để truy xuất song song đa văn bản.',
  },
  validator: {
    id: 'validator',
    code: 'KHU VỰC 04',
    name: 'Citation Validator',
    viTitle: 'Trung tâm Kiểm chứng Trích dẫn Pháp luật',
    subtitle: 'AI Answer → Extract Claims → Match Evidence → Validate → PASS / FAIL / INSUFFICIENT EVIDENCE',
    color: '#D4AF37',
    accent: '#22D3EE',
    position: [-15, 0, 11],
    cameraPos: [-24.5, 12.5, 21.5],
    target: [-15, 2.2, 11],
    agentPos: [-10.0, 0, 7.8],
    videoId: 'video-04',
    guideSpeech:
      'Citation Validator là lớp bảo vệ cốt lõi: tách từng nhận định pháp lý (Legal Claim) và đối chiếu trực tiếp với văn bản gốc. Hệ thống không bao giờ tự gán PASS giả nếu thiếu căn cứ hoặc đang ở chế độ DEMO.',
  },
  arena: {
    id: 'arena',
    code: 'KHU VỰC 05',
    name: 'Demo Arena',
    viTitle: 'Sân khấu Trình diễn Hệ thống',
    subtitle: 'Hợp nhất RAG · AI Agent · Citation Validator & Mở tra cứu trực tiếp',
    color: '#0EA5E9',
    accent: '#D4AF37',
    position: [0, 0, -18],
    cameraPos: [0, 13.5, -3.5],
    target: [0, 2.4, -18],
    agentPos: [4.2, 0, -13.2],
    videoId: 'video-05',
    guideSpeech:
      'Demo Arena là sân khấu trình diễn tổng hợp dành cho buổi bảo vệ đồ án: xem video giới thiệu, chọn tình huống pháp luật mẫu, chạy trực tiếp toàn bộ pipeline và mở giao diện tra cứu thực tế.',
  },
};

export const LEGAL_DOMAINS: LegalDomainItem[] = [
  {
    id: 'lao-dong',
    name: 'Lao động',
    shortName: 'Lao động',
    color: '#22D3EE',
    emblemType: 'worker',
    questionDomain: 'LAO ĐỘNG',
    supabaseDomains: ['lao_dong'],
    docKeywords: ['lao động', 'bảo hiểm xã hội', 'bảo hiểm y tế', 'tuổi nghỉ hưu', 'mức lương', 'việc làm'],
    description:
      'Quan hệ lao động, hợp đồng lao động (kể cả HĐLĐ điện tử), tiền lương, tuổi nghỉ hưu, an toàn vệ sinh lao động, việc làm và đơn phương chấm dứt hợp đồng.',
    commonIssues: [
      'Điều kiện đơn phương chấm dứt hợp đồng lao động và nghĩa vụ báo trước',
      'Tiền lương tối thiểu, lương cơ sở, làm thêm giờ, tuổi nghỉ hưu và trợ cấp thôi việc',
      'Quyền lợi người lao động, an toàn vệ sinh lao động và xử phạt VPHC lao động',
    ],
    corpusNote: 'Có 13 văn bản thật (Bộ luật Lao động, Luật Việc làm, Luật BHXH, ATVSLĐ, các Nghị định hướng dẫn) và 62 câu hỏi mẫu.',
  },
  {
    id: 'dat-dai-nha-o',
    name: 'Đất đai và nhà ở',
    shortName: 'Đất đai & Nhà ở',
    color: '#2DD4BF',
    emblemType: 'house_land',
    questionDomain: 'DÂN SỰ',
    questionCategories: ['Đất đai', 'Nhà ở'],
    supabaseDomains: ['dat_dai'],
    docKeywords: ['đất đai', 'nhà ở'],
    description:
      'Quyền sử dụng đất theo Luật Đất đai 2024, cấp Giấy chứng nhận, chuyển nhượng, tặng cho, mua bán và cho thuê theo Luật Nhà ở 2023.',
    commonIssues: [
      'Điều kiện chuyển nhượng, tặng cho và tách thửa quyền sử dụng đất',
      'Giao dịch mua bán, cho thuê nhà ở và quyền sở hữu theo Luật Nhà ở 2023',
      'Tranh chấp ranh giới, thu hồi đất, bồi thường và hướng dẫn theo NĐ 102/2024/NĐ-CP',
    ],
    corpusNote: 'Có Luật Đất đai 2024 (31/2024/QH15), Luật Nhà ở 2023 (27/2023/QH15), NĐ 102/2024/NĐ-CP và 32 câu hỏi mẫu.',
  },
  {
    id: 'hon-nhan-gia-dinh',
    name: 'Hôn nhân và gia đình',
    shortName: 'Hôn nhân & GĐ',
    color: '#60A5FA',
    emblemType: 'family',
    questionDomain: 'DÂN SỰ',
    questionCategories: ['Hôn nhân và gia đình'],
    docKeywords: ['hôn nhân và gia đình', 'hộ tịch'],
    description:
      'Điều kiện kết hôn, đăng ký hộ tịch, tài sản chung – tài sản riêng vợ chồng, ly hôn, quyền nuôi con và nghĩa vụ cấp dưỡng.',
    commonIssues: [
      'Điều kiện kết hôn, đăng ký hộ tịch và chế độ tài sản của vợ chồng',
      'Thủ tục thuận tình ly hôn và đơn phương ly hôn',
      'Quyền trực tiếp nuôi con sau ly hôn và mức cấp dưỡng',
    ],
    corpusNote: 'Có Luật Hôn nhân và Gia đình (52/2014/QH13), Luật Hộ tịch (03/2026/QH16) và 18 câu hỏi mẫu.',
  },
  {
    id: 'thua-ke',
    name: 'Thừa kế',
    shortName: 'Thừa kế',
    color: '#D4AF37',
    emblemType: 'inheritance',
    questionDomain: 'DÂN SỰ',
    questionCategories: ['Thừa kế'],
    docKeywords: ['dân sự', 'tố tụng dân sự', 'công chứng', 'dòng họ'],
    description:
      'Di chúc hợp pháp, công chứng di chúc, hàng thừa kế theo pháp luật, tài sản chung dòng họ và chia di sản.',
    commonIssues: [
      'Điều kiện có hiệu lực của di chúc bằng văn bản, công chứng và di chúc miệng',
      'Phân chia di sản theo pháp luật và xác định hàng thừa kế',
      'Thời hiệu khởi kiện chia di sản và giải quyết tranh chấp tài sản chung dòng họ',
    ],
    corpusNote: 'Đối chiếu Bộ luật Dân sự, Luật Công chứng, NQ 01/2020/NQ-HĐTP và 18 câu hỏi Thừa kế.',
  },
  {
    id: 'giao-thong',
    name: 'Giao thông',
    shortName: 'Giao thông',
    color: '#38BDF8',
    emblemType: 'traffic_light',
    questionDomain: 'GIAO THÔNG',
    supabaseDomains: ['giao_thong'],
    docKeywords: ['giao thông', 'đường bộ', 'tốc độ', 'tải trọng', 'bến xe', 'lái xe'],
    description:
      'Luật Đường bộ, Luật Trật tự ATGT đường bộ 2024, đào tạo & sát hạch GPLX, tốc độ, tải trọng và xử phạt trừ điểm GPLX (NĐ 168/2024 & NĐ 238/2026).',
    commonIssues: [
      'Quy tắc tham gia giao thông, tốc độ, khoảng cách an toàn và thu phí cao tốc',
      'Hạng giấy phép lái xe, đào tạo sát hạch, trừ điểm & phục hồi điểm GPLX',
      'Xử phạt vi phạm nồng độ cồn, vượt đèn đỏ, xe quá tải theo NĐ 168/2024/NĐ-CP',
    ],
    corpusNote: 'Có 14 văn bản Luật/Nghị định/Thông tư Giao thông (1.199 chunks) và 46 câu hỏi mẫu.',
  },
  {
    id: 'hop-dong-dan-su',
    name: 'Hợp đồng và dân sự',
    shortName: 'Hợp đồng & DS',
    color: '#3B82F6',
    emblemType: 'contract_pen',
    questionDomain: 'DÂN SỰ',
    questionCategories: ['Hợp đồng', 'Vay nợ', 'Bồi thường thiệt hại'],
    docKeywords: [
      'dân sự',
      'biện pháp bảo đảm',
      'bảo đảm thực hiện nghĩa vụ',
      'sở hữu trí tuệ',
      'người tiêu dùng',
      'công chứng',
      'lãi suất',
      'bồi thường thiệt hại',
    ],
    excludeDocKeywords: ['luật đất đai'],
    description:
      'Giao kết hợp đồng dân sự, vay tài sản & lãi suất, biện pháp bảo đảm, công chứng, bảo vệ người tiêu dùng và bồi thường thiệt hại ngoài hợp đồng.',
    commonIssues: [
      'Hình thức hợp đồng, điều kiện có hiệu lực, công chứng và trường hợp vô hiệu',
      'Hợp đồng vay tài sản, lãi suất, phạt vi phạm (NQ 01/2019) và đăng ký biện pháp bảo đảm',
      'Trách nhiệm bồi thường thiệt hại ngoài hợp đồng (NQ 02/2022) & quyền lợi người tiêu dùng',
    ],
    corpusNote: 'Có Bộ luật Dân sự, Luật Công chứng, Bảo vệ NTD, NĐ 21/2021, NĐ 99/2022, các NQ HĐTP và 48 câu hỏi mẫu.',
  },
  {
    id: 'kinh-doanh-doanh-nghiep',
    name: 'Kinh doanh và doanh nghiệp',
    shortName: 'Kinh doanh & DN',
    color: '#818CF8',
    emblemType: 'business_office',
    questionDomain: null,
    docKeywords: ['sở hữu trí tuệ', 'người tiêu dùng'],
    excludeDocKeywords: ['tố tụng dân sự'],
    description:
      'Sở hữu trí tuệ trong thương mại, bảo vệ quyền lợi người tiêu dùng và khung pháp lý kinh doanh (chưa nạp riêng Luật Doanh nghiệp).',
    commonIssues: [
      'Quyền sở hữu công nghiệp, nhãn hiệu và bản quyền (Luật SHTT 50/2005/QH11 trong kho)',
      'Trách nhiệm tổ chức, cá nhân kinh doanh với người tiêu dùng (Luật 19/2023/QH15 trong kho)',
      'Đăng ký thành lập & quản trị doanh nghiệp (chưa nạp Luật Doanh nghiệp — trả INSUFFICIENT EVIDENCE)',
    ],
    corpusNote: 'Hiện có Luật Sở hữu trí tuệ & Luật Bảo vệ quyền lợi người tiêu dùng; chưa nạp Luật Doanh nghiệp.',
  },
  {
    id: 'giao-duc-dao-tao',
    name: 'Giáo dục và đào tạo',
    shortName: 'Giáo dục & ĐT',
    color: '#93C5FD',
    emblemType: 'education_cap',
    questionDomain: 'GIÁO DỤC',
    supabaseDomains: ['giao_duc'],
    docKeywords: ['giáo dục', 'tuyển sinh', 'đào tạo', 'nhà giáo', 'trẻ em', 'học phí', 'dạy thêm', 'tốt nghiệp'],
    description:
      'Luật Giáo dục, Giáo dục đại học, Giáo dục nghề nghiệp, Luật Nhà giáo, Luật Trẻ em, quy chế thi THPT, tuyển sinh, học phí và dạy thêm học thêm.',
    commonIssues: [
      'Quy chế đào tạo đại học, tuyển sinh ĐH/THCS/THPT và thi tốt nghiệp THPT',
      'Chính sách học phí, miễn giảm học phí (NĐ 238/2025, NQ 217/2025) và quy định dạy thêm (TT 29/2024)',
      'Môi trường giáo dục an toàn, quyền trẻ em và xử phạt VPHC trong lĩnh vực giáo dục',
    ],
    corpusNote: 'Nhóm lớn nhất trong kho: 25 văn bản thật (1.372 chunks) và 45 câu hỏi mẫu Giáo dục.',
  },
  {
    id: 'hinh-su-to-tung',
    name: 'Hình sự và tố tụng',
    shortName: 'Hình sự & TT',
    color: '#F59E0B',
    emblemType: 'justice_gavel',
    questionDomain: null,
    docKeywords: ['tố tụng'],
    description:
      'Thẩm quyền Tòa án, chứng cứ và trình tự giải quyết vụ án dân sự; sẵn sàng mở rộng Bộ luật Hình sự vào kho RAG.',
    commonIssues: [
      'Trình tự, thủ tục giải quyết vụ án và chứng cứ theo Bộ luật Tố tụng dân sự (12/VBHN-VPQH)',
      'Tội danh và khung hình phạt hình sự (chưa nạp Bộ luật Hình sự — hệ thống báo INSUFFICIENT EVIDENCE)',
    ],
    corpusNote: 'Hiện có Bộ luật Tố tụng dân sự (645 chunks); chưa nạp Bộ luật Hình sự — trả INSUFFICIENT EVIDENCE khi hỏi về hình sự.',
  },
  {
    id: 'thue',
    name: 'Thuế',
    shortName: 'Thuế',
    color: '#EAB308',
    emblemType: 'tax_calc',
    questionDomain: null,
    docKeywords: ['thuế'],
    description:
      'Nghĩa vụ kê khai, quyết toán thuế thu nhập cá nhân, thuế doanh nghiệp và hóa đơn chứng từ.',
    commonIssues: [
      'Kê khai và quyết toán thuế (chưa có Luật Quản lý thuế trong kho văn bản hiện tại)',
      'Citation Validator sẽ giữ trạng thái INSUFFICIENT EVIDENCE thay vì tự suy diễn',
    ],
    corpusNote: 'Lĩnh vực chưa nạp văn bản Luật Thuế (0 văn bản) — minh bạch hiển thị giới hạn dữ liệu.',
  },
  {
    id: 'bao-hiem',
    name: 'Bảo hiểm',
    shortName: 'Bảo hiểm',
    color: '#06B6D4',
    emblemType: 'insurance_umbrella',
    questionDomain: 'LAO ĐỘNG',
    questionCategories: ['Tiền lương và bảo hiểm'],
    docKeywords: ['bảo hiểm xã hội', 'bảo hiểm y tế', 'hưu trí'],
    description:
      'Bảo hiểm xã hội bắt buộc & tự nguyện (Luật BHXH 2024), bảo hiểm y tế (NĐ 188/2025), trợ cấp hưu trí xã hội và chế độ ốm đau, thai sản, hưu trí.',
    commonIssues: [
      'Điều kiện hưởng chế độ ốm đau, thai sản, hưu trí và trợ cấp hưu trí xã hội',
      'Mức đóng, thời gian đóng BHXH, BHXH một lần và quyền lợi Bảo hiểm y tế',
      'Trách nhiệm đóng bảo hiểm và xử phạt vi phạm hành chính về BHXH',
    ],
    corpusNote: 'Có Luật BHXH 2024, NĐ 158/2025, NĐ 176/2025, NĐ 188/2025 (BHYT), NĐ 283/2026 và 16 câu hỏi mẫu.',
  },
];

export const AGENT_FEATURED_SCENARIO = {
  question: 'Công ty đơn phương chấm dứt hợp đồng lao động với người lao động.',
  branches: [
    {
      id: 'branch-1',
      title: 'Điều kiện chấm dứt hợp đồng',
      query: 'căn cứ người sử dụng lao động được quyền đơn phương chấm dứt hợp đồng lao động',
      color: '#22D3EE',
      detail: 'Xác định các căn cứ hợp pháp và các trường hợp pháp luật cấm đơn phương chấm dứt.',
    },
    {
      id: 'branch-2',
      title: 'Nghĩa vụ thông báo',
      query: 'thời hạn báo trước khi người sử dụng lao động đơn phương chấm dứt hợp đồng lao động',
      color: '#38BDF8',
      detail: 'Kiểm tra số ngày báo trước bắt buộc theo từng loại hợp đồng lao động.',
    },
    {
      id: 'branch-3',
      title: 'Quyền lợi người lao động',
      query: 'trợ cấp thôi việc thanh toán tiền lương bảo hiểm xã hội khi chấm dứt hợp đồng',
      color: '#34D399',
      detail: 'Tổng hợp tiền lương chưa thanh toán, phép năm, trợ cấp thôi việc và chốt sổ BHXH.',
    },
    {
      id: 'branch-4',
      title: 'Trách nhiệm của người sử dụng lao động',
      query: 'trách nhiệm bồi thường khi đơn phương chấm dứt hợp đồng lao động trái pháp luật',
      color: '#D4AF37',
      detail: 'Nghĩa vụ nhận lại làm việc hoặc bồi thường, thanh toán đúng hạn theo luật định.',
    },
  ],
};

export const VIDEOS: VideoShowcaseItem[] = [
  {
    id: 'video-01',
    code: 'VIDEO 01',
    title: 'Project Introduction — Bài toán, Mục tiêu & Giải pháp',
    subtitle: 'Tổng quan kiến trúc LEGAL AI ASSISTANT (RAG + Multi-Agent + Citation Validator)',
    zoneId: 'discovery',
    duration: '01:45',
    videoSrc: null,
    accentFrom: '#0A1D42',
    accentTo: '#2563EB',
    badge: 'VIDEO COMING SOON',
    summary:
      'Giới thiệu bối cảnh tra cứu pháp luật Việt Nam, hạn chế của LLM thuần túy (ảo giác điều luật) và giải pháp kết hợp RAG + LangGraph Agent + Citation Validator.',
    beats: [
      {
        time: '00:00',
        title: '01 · Đặt vấn đề',
        speaker: 'AI Guide',
        caption:
          'Người dân và sinh viên thường gặp khó khăn khi tra cứu chồng chéo nhiều văn bản luật theo đúng Điều, Khoản, Điểm và thời điểm hiệu lực.',
      },
      {
        time: '00:35',
        title: '02 · Mục tiêu thiết kế',
        speaker: 'AI Guide',
        caption:
          'Xây dựng hệ thống tra cứu pháp luật thông minh bằng tiếng Việt: tìm kiếm chính xác, trích dẫn nguyên văn và tự kiểm chứng độ tin cậy.',
      },
      {
        time: '01:10',
        title: '03 · Kiến trúc 3 tầng',
        speaker: 'AI Guide',
        caption:
          'Kết hợp Kho tri thức RAG trên Supabase pgvector/FTS, Multi-Agent điều phối suy luận và Citation Validator 6 tiêu chí nhằm chống bịa đặt thông tin.',
      },
    ],
  },
  {
    id: 'video-02',
    code: 'VIDEO 02',
    title: 'RAG Retrieval — Truy xuất Văn bản Pháp luật',
    subtitle: 'Quy trình Chunking Điều/Khoản/Điểm, Embedding & Supabase Vector / FTS',
    zoneId: 'rag',
    duration: '01:30',
    videoSrc: null,
    accentFrom: '#082F49',
    accentTo: '#06B6D4',
    badge: 'VIDEO COMING SOON',
    summary:
      'Minh họa trực quan cách hệ thống tách văn bản quy phạm pháp luật mà không làm rách Điều/Khoản, nhúng vector vào Supabase pgvector và truy xuất top-k đoạn luật có hiệu lực.',
    beats: [
      {
        time: '00:00',
        title: '01 · Tiền xử lý & Chunking',
        speaker: 'RAG Pipeline',
        caption:
          'Văn bản pháp luật được phân tách theo cấu trúc Phần → Chương → Mục → Điều → Khoản → Điểm kèm metadata số hiệu và ngày hiệu lực.',
      },
      {
        time: '00:32',
        title: '02 · Vector Embedding & Supabase pgvector',
        speaker: 'RAG Pipeline',
        caption:
          'Câu hỏi người dùng được chuẩn hóa và chuyển thành vector ngữ nghĩa để truy vấn trên Supabase pgvector / Full-Text Search theo phiên bản ACTIVE.',
      },
      {
        time: '01:02',
        title: '03 · Retrieved Legal Chunks',
        speaker: 'RAG Pipeline',
        caption:
          'Trả về các đoạn điều luật liên quan nhất kèm điểm tương đồng và tình trạng hiệu lực pháp lý làm ngữ cảnh sạch cho tầng Agent.',
      },
    ],
  },
  {
    id: 'video-03',
    code: 'VIDEO 03',
    title: 'AI Agent — Phân tích & Tổng hợp Đa văn bản',
    subtitle: 'LangGraph Multi-Agent phân rã câu hỏi thành nhiều nhánh pháp lý',
    zoneId: 'agent',
    duration: '01:50',
    videoSrc: null,
    accentFrom: '#0F2544',
    accentTo: '#0284C7',
    badge: 'VIDEO COMING SOON',
    summary:
      'Minh họa tình huống đơn phương chấm dứt hợp đồng lao động: Agent tách thành 4 nhánh truy vấn độc lập, đối chiếu đa văn bản và tổng hợp câu trả lời có cấu trúc.',
    beats: [
      {
        time: '00:00',
        title: '01 · Nhận diện đa vấn đề',
        speaker: 'LangGraph Agent',
        caption:
          'Với câu hỏi "Công ty đơn phương chấm dứt hợp đồng lao động với người lao động", Agent phát hiện nhiều khía cạnh pháp lý cần làm rõ.',
      },
      {
        time: '00:38',
        title: '02 · Phân chia sub-query',
        speaker: 'LangGraph Agent',
        caption:
          'Tách thành 4 nhánh: Điều kiện chấm dứt hợp đồng, Nghĩa vụ thông báo, Quyền lợi người lao động và Trách nhiệm người sử dụng lao động.',
      },
      {
        time: '01:15',
        title: '03 · Tổng hợp & Self-Correction',
        speaker: 'LangGraph Agent',
        caption:
          'Hợp nhất kết quả từ nhiều văn bản và tự động kích hoạt vòng lặp truy xuất bổ sung nếu Citation Validator phát hiện thiếu bằng chứng.',
      },
    ],
  },
  {
    id: 'video-04',
    code: 'VIDEO 04',
    title: 'Citation Validator — Kiểm chứng Tính chính xác Trích dẫn',
    subtitle: 'Đối chiếu Claim – Evidence 6 tiêu chí, phân biệt PASS / FAIL / INSUFFICIENT EVIDENCE',
    zoneId: 'validator',
    duration: '01:40',
    videoSrc: null,
    accentFrom: '#291D04',
    accentTo: '#D4AF37',
    badge: 'VIDEO COMING SOON',
    summary:
      'Minh họa cơ chế trích xuất từng nhận định pháp lý, so khớp với văn bản gốc theo 6 tiêu chí và kiên quyết giữ trạng thái FAIL hoặc INSUFFICIENT EVIDENCE khi thiếu căn cứ.',
    beats: [
      {
        time: '00:00',
        title: '01 · Extract Legal Claims',
        speaker: 'Citation Validator',
        caption:
          'Hệ thống tách câu trả lời của AI thành từng nhận định pháp lý độc lập gắn với tên văn bản và Điều/Khoản được viện dẫn.',
      },
      {
        time: '00:34',
        title: '02 · Đối chiếu 6 tiêu chí',
        speaker: 'Citation Validator',
        caption:
          'Kiểm tra tồn tại văn bản, số hiệu hợp lệ, đúng Điều/Khoản, khớp trích đoạn nguyên văn, mức độ hỗ trợ Claim và hiệu lực pháp lý.',
      },
      {
        time: '01:08',
        title: '03 · Quyết định trung thực',
        speaker: 'Citation Validator',
        caption:
          'Chỉ gán PASS khi có bằng chứng trực tiếp hỗ trợ; mâu thuẫn trả FAIL; thiếu nguồn hoặc ở chế độ DEMO luôn trả INSUFFICIENT EVIDENCE.',
      },
    ],
  },
  {
    id: 'video-05',
    code: 'VIDEO 05',
    title: 'Full System Demo — Trình diễn Toàn bộ Sản phẩm',
    subtitle: 'End-to-End từ Câu hỏi người dùng đến Câu trả lời 5 phần có kiểm chứng',
    zoneId: 'arena',
    duration: '02:10',
    videoSrc: null,
    accentFrom: '#061B3A',
    accentTo: '#0891B2',
    badge: 'VIDEO COMING SOON',
    summary:
      'Trình diễn toàn trình trên sân khấu Demo Arena: nhập câu hỏi pháp luật thực tế, theo dõi 7 bước xử lý, xem nguồn văn bản gốc và kiểm tra trạng thái trích dẫn.',
    beats: [
      {
        time: '00:00',
        title: '01 · Nhập câu hỏi tại AI Workspace',
        speaker: 'Full System',
        caption:
          'Người dùng có thể chọn lĩnh vực pháp luật hoặc đặt câu hỏi tự nhiên ngay trên Legal AI Application Mode mà không cần thao tác 3D.',
      },
      {
        time: '00:42',
        title: '02 · Thực thi Pipeline 7 bước',
        speaker: 'Full System',
        caption:
          'FastAPI Backend điều phối RAG, LangGraph Agent và Citation Validator, ghi nhận thời gian xử lý và nhật ký kiểm chứng thực tế.',
      },
      {
        time: '01:25',
        title: '03 · Kết quả chuẩn 5 phần',
        speaker: 'Full System',
        caption:
          'Trả về Tóm tắt vấn đề, Phân tích pháp lý, Căn cứ pháp lý bấm xem nguyên văn, Hướng xử lý tham khảo và Trạng thái kiểm chứng minh bạch.',
      },
    ],
  },
  {
    id: 'video-06',
    code: 'CHƯƠNG 06',
    title: 'Tương lai Công lý Số — Justice Hall',
    subtitle: 'Hành trình xây dựng trợ lý pháp luật thông minh, minh bạch và dễ tiếp cận cho mọi người',
    zoneId: 'overview',
    duration: '01:40',
    videoSrc: null,
    accentFrom: '#8B5CF6',
    accentTo: '#D6B36A',
    badge: 'THE JOURNEY OF JUSTICE',
    summary:
      'Tổng kết hành trình từ câu hỏi pháp luật đến câu trả lời có căn cứ Supabase và trích dẫn được kiểm chứng, mở ra tương lai phổ cập pháp luật minh bạch.',
    beats: [
      {
        time: '00:00',
        title: '01 · Biểu tượng Cân Công Lý',
        speaker: 'Justice Hall',
        caption:
          'Mọi câu trả lời pháp lý đều đặt sự chính xác, minh bạch và trích dẫn văn bản gốc lên hàng đầu — không suy đoán, không bịa đặt.',
      },
      {
        time: '00:35',
        title: '02 · Hệ sinh thái Cloud 24/7',
        speaker: 'Cloud Architecture',
        caption:
          'Kết nối trực tiếp Next.js 3D World, FastAPI Production, Supabase 67 văn bản / 7.415 chunks và mô hình LLM Tiếng Việt.',
      },
      {
        time: '01:10',
        title: '03 · Trải nghiệm ngay Legal AI Chat',
        speaker: 'Call to Action',
        caption:
          'Bắt đầu đặt câu hỏi pháp luật thực tế ngay tại AI Chat Workspace hoặc tiếp tục khám phá từng phân khu trong Thế giới 3D.',
      },
    ],
  },
];

export const PRESENTATION_CHAPTERS: PresentationChapter[] = [
  {
    id: 'ch-1',
    index: 1,
    title: 'Toàn cảnh LEGAL AI WORLD',
    zoneId: 'overview',
    agentAnim: 'greeting',
    videoId: 'video-01',
    durationSec: 12,
    talkingPoints: [
      'Bài toán: Tra cứu pháp luật Việt Nam bằng ngôn ngữ tự nhiên với yêu cầu trích dẫn đúng Điều/Khoản/Điểm và không ảo giác.',
      'Thông điệp cốt lõi: "Tra cứu pháp luật thông minh – Tìm kiếm chính xác – Trích dẫn có kiểm chứng."',
      'Kiến trúc 3 tầng hợp nhất trên FastAPI Backend: RAG (Supabase pgvector/FTS) → LangGraph Multi-Agent → Citation Validator 6 tiêu chí.',
    ],
  },
  {
    id: 'ch-2',
    index: 2,
    title: 'Khu vực 01 — Legal Discovery (11 Lĩnh vực)',
    zoneId: 'discovery',
    agentAnim: 'pointing',
    videoId: 'video-01',
    durationSec: 12,
    talkingPoints: [
      'Quảng trường 3D gồm 11 mô hình biểu tượng đại diện các lĩnh vực pháp luật thiết yếu trong đời sống (bao phủ 67 văn bản thật).',
      'Kết nối trực tiếp bộ 269 câu hỏi mẫu & kho văn bản thật của dự án qua REST API.',
      'Minh bạch độ phủ dữ liệu: không tự bịa nội dung pháp luật cho các lĩnh vực chưa nạp văn bản (như Thuế, Hình sự).',
    ],
  },
  {
    id: 'ch-3',
    index: 3,
    title: 'Khu vực 02 — RAG Library & Supabase pgvector',
    zoneId: 'rag',
    agentAnim: 'explaining',
    videoId: 'video-02',
    durationSec: 14,
    talkingPoints: [
      'Luồng chuẩn: User Question → Query Processing → Embedding → Supabase Vector / FTS → Retrieved Legal Chunks.',
      'Chunking giữ nguyên cấu trúc Phần → Chương → Mục → Điều → Khoản → Điểm kèm phiên bản ACTIVE.',
      'Cho phép kiểm thử truy xuất trực tiếp trên API /api/rag/search và xem từng chunk nguyên văn.',
    ],
  },
  {
    id: 'ch-4',
    index: 4,
    title: 'Khu vực 03 — AI Agent Center',
    zoneId: 'agent',
    agentAnim: 'explaining',
    videoId: 'video-03',
    durationSec: 14,
    talkingPoints: [
      'Phân tích câu hỏi đa vấn đề như tình huống đơn phương chấm dứt hợp đồng lao động thành 4 nhánh truy vấn 3D.',
      'Truy xuất song song đa văn bản và tổng hợp lập luận pháp lý rõ ràng.',
      'Tích hợp vòng lặp Self-Correction khi bằng chứng chưa đủ hoặc chưa đạt kiểm chứng.',
    ],
  },
  {
    id: 'ch-5',
    index: 5,
    title: 'Khu vực 04 — Citation Validator',
    zoneId: 'validator',
    agentAnim: 'pointing',
    videoId: 'video-04',
    durationSec: 16,
    talkingPoints: [
      'Khu vực trọng tâm: AI Generated Answer → Extract Legal Claims → Match Legal Evidence → Validate Citations → Result.',
      'Phân biệt chặt chẽ PASS, FAIL và INSUFFICIENT EVIDENCE theo 6 tiêu chí trên văn bản gốc.',
      'Tuyệt đối không giả mạo kết quả PASS khi thiếu bằng chứng hoặc ở chế độ DEMO.',
    ],
  },
  {
    id: 'ch-6',
    index: 6,
    title: 'Khu vực 05 — Demo Arena & Trải nghiệm Trực tiếp',
    zoneId: 'arena',
    agentAnim: 'explaining',
    videoId: 'video-05',
    durationSec: 14,
    talkingPoints: [
      'Sân khấu trình diễn kết hợp màn hình lớn, chọn tình huống pháp luật mẫu hoặc chạy demo trực tiếp /api/chat.',
      'Chuyển ngay sang Legal AI Application Mode (giao diện tra cứu thực tế thân thiện cho người dùng phổ thông).',
      'Hỗ trợ chế độ Fallback 2D mượt mà cho thiết bị cấu hình trung bình hoặc không bật WebGL.',
    ],
  },
  {
    id: 'ch-7',
    index: 7,
    title: 'Tổng kết & Quay về Toàn cảnh',
    zoneId: 'overview',
    agentAnim: 'greeting',
    videoId: 'video-05',
    durationSec: 10,
    talkingPoints: [
      'Sẵn sàng phục vụ phần hỏi đáp & kiểm thử trực tiếp của Hội đồng bảo vệ đồ án.',
      'Mời nhấn "Mở Legal AI App" để thử tra cứu câu hỏi pháp luật thực tế ngay lập tức.',
    ],
  },
];

export const AI_GUIDE_TOPICS: Record<
  'welcome' | 'rag' | 'agent' | 'validator',
  { title: string; anim: AgentAnimationState; text: string }
> = {
  welcome: {
    title: 'Trợ lý Hướng dẫn 3D · LEGAL AI',
    anim: 'greeting',
    text: 'Xin chào! Tôi là hướng dẫn viên AI của LEGAL AI WORLD. Tôi có thể giới thiệu từng khu vực, mô phỏng RAG, AI Agent và Citation Validator. Lưu ý: tôi chỉ giải thích hệ thống và không đưa ra kết luận pháp luật thay cho AI tra cứu thực tế.',
  },
  rag: {
    title: 'Giải thích quy trình RAG',
    anim: 'explaining',
    text: 'RAG tách văn bản luật theo Điều/Khoản/Điểm, lưu trữ & tìm kiếm vector/FTS trên Supabase pgvector và truy xuất đúng các đoạn luật liên quan làm căn cứ cho câu trả lời, giúp giảm thiểu sai lệch trích dẫn.',
  },
  agent: {
    title: 'Giải thích vai trò AI Agent',
    anim: 'pointing',
    text: 'AI Agent tiếp nhận câu hỏi phức tạp, tách thành các vấn đề pháp lý con, truy xuất đa văn bản và phối hợp với Citation Validator để tự kiểm tra lại câu trả lời.',
  },
  validator: {
    title: 'Giải thích Citation Validator',
    anim: 'explaining',
    text: 'Citation Validator trích xuất từng nhận định pháp lý và đối chiếu 6 tiêu chí với văn bản gốc. Nếu thiếu bằng chứng hoặc đang ở DEMO mode, kết quả luôn giữ ở mức INSUFFICIENT EVIDENCE / UNVERIFIED.',
  },
};
