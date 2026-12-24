/* ==========================================================================
   SPHOTIK (স্ফটিক) — Rich Bangla + Banglish Mock Data
   Designed to map 1:1 to Django template context / JSON API in Phase 2.
   ========================================================================== */

(function (global) {
  'use strict';

  const BUSINESS_RULES = Object.freeze({
    MAX_BORROW_BOOKS: 5,
    MAX_BORROW_VALUE_BDT: 3000,
    MIN_FUND_BDT: 300,
    MAX_FUND_BDT: 3000,
    MEMBERSHIP_YEARS: 3,
    LOAN_DAYS: 30,
    SERVICE_FEE_BDT: 1,
    COURIER_DHAKA_INSIDE_BDT: 150,
    COURIER_DHAKA_OUTSIDE_BDT: 230,
    NEW_COPY_EXTRA_DELIVERY_BDT: 0,
    WHATSAPP_NUMBER: '8801711000000',
    CONTACT_EMAIL: 'hello@sphotik.com',
    ASSETS: Object.freeze({
      LOGO_DARK_MARK: 'assets/Sphotik dark@3x.png',
      LOGO_LIGHT_MARK: 'assets/Sphotik Light@3x.png',
      LOGO_DARK_LOCKUP: 'assets/Sphotik dark.png',
      LOGO_LIGHT_LOCKUP: 'assets/Sphotik light.png'
    })
  });

  /* ------------------------------------------------------------------------
     1. CATEGORIES (8 Bangla Categories)
     ------------------------------------------------------------------------ */
  const CATEGORIES = [
    { slug: 'uponyas', name_bn: 'উপন্যাস', name_en: 'Novel' },
    { slug: 'probondho-dorshon', name_bn: 'প্রবন্ধ ও দর্শন', name_en: 'Essays & Philosophy' },
    { slug: 'itihas-muktijuddho', name_bn: 'ইতিহাস ও মুক্তিযুদ্ধ', name_en: 'History & Liberation War' },
    { slug: 'kobita', name_bn: 'কবিতা', name_en: 'Poetry' },
    { slug: 'onubad', name_bn: 'অনুবাদ সাহিত্য', name_en: 'Translated Literature' },
    { slug: 'attojiboni', name_bn: 'আত্মজীবনী', name_en: 'Autobiography' },
    { slug: 'chotogolpo', name_bn: 'ছোটগল্প', name_en: 'Short Stories' },
    { slug: 'biggan-chinta', name_bn: 'বিজ্ঞান ও চিন্তা', name_en: 'Science & Thought' }
  ];

  /* ------------------------------------------------------------------------
     2. BOOKS (20 Authentic Bangladeshi & World-Classic Books)
     ------------------------------------------------------------------------ */
  const RAW_BOOKS = [
    {
      id: 1,
      slug: 'jodyopi-amar-guru',
      title_bn: 'যদ্যপি আমার গুরু',
      title_banglish: ['jodyopi amar guru', 'joddyopi amar guru', 'jodyopi', 'jodopi', 'jadapi amar guru'],
      author_bn: 'আহমদ ছফা',
      author_banglish: ['ahmad sofa', 'ahmad safa', 'ahmed sofa', 'ahmed chofa', 'ahmod chofa'],
      publisher_bn: 'মাওলা ব্রাদার্স',
      category_slug: 'probondho-dorshon',
      category_bn: 'প্রবন্ধ ও দর্শন',
      pages: 136,
      year: 1998,
      language_bn: 'বাংলা',
      mrp: 320,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 3,
      cover_palette: 'cover-forest',
      cover_image: null,
      summary_bn: 'জাতীয় অধ্যাপক আবদুর রাজ্জাকের সাথে আহমদ ছফার দীর্ঘ আলাপচারিতা, জ্ঞানচর্চা, ইতিহাসবোধ ও সমকালীন সমাজ-রাজনীতির তীক্ষ্ণ বিশ্লেষণ নিয়ে রচিত বাংলা সাহিত্যের অন্যতম শ্রেষ্ঠ স্মৃতিগদ্য।'
    },
    {
      id: 2,
      slug: 'chilekothar-sepai',
      title_bn: 'চিলেকোঠার সেপাই',
      title_banglish: ['chilekothar sepai', 'chilekotha', 'chileykothar sepai', 'sepai'],
      author_bn: 'আখতারুজ্জামান ইলিয়াস',
      author_banglish: ['akhtaruzzaman elias', 'akhtaruzzaman ilias', 'elias', 'akhteruzzaman elias'],
      publisher_bn: 'ইউপিএল (ইউনিভার্সিটি প্রেস লিমিটেড)',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 344,
      year: 1986,
      language_bn: 'বাংলা',
      mrp: 550,
      sale_discount_percent: 18,
      can_buy_new: true,
      available_copies: 2,
      cover_palette: 'cover-terracotta',
      cover_image: null,
      summary_bn: 'উনসত্তরের গণঅভ্যুত্থানের উত্তাল দিনগুলোতে পুরান ঢাকা ও যমুনার চরের মানুষের সংগ্রাম, স্বপ্ন ও শ্রেণিচেতনার মহাকাব্যিক আখ্যান।'
    },
    {
      id: 3,
      slug: 'putulnacher-itikotha',
      title_bn: 'পুতুলনাচের ইতিকথা',
      title_banglish: ['putulnacher itikotha', 'putul nacher itikotha', 'putulnacher itikatha', 'putul nach'],
      author_bn: 'মানিক বন্দ্যোপাধ্যায়',
      author_banglish: ['manik bandopadhyay', 'manik bandyopadhyay', 'manik bondopadhyay'],
      publisher_bn: 'ঐতিহ্য',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 272,
      year: 1936,
      language_bn: 'বাংলা',
      mrp: 380,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 0,
      cover_palette: 'cover-parchment',
      cover_image: null,
      summary_bn: 'গাওদিয়া গ্রামের চিকিৎসক শশী, কুসুম ও পরানের জীবনবোধ, অদৃষ্টবাদ ও মানবমনের জটিল টানাপোড়েন নিয়ে মানিক বন্দ্যোপাধ্যায়ের কালজয়ী উপন্যাস।'
    },
    {
      id: 4,
      slug: 'padma-nadir-majhi',
      title_bn: 'পদ্মানদীর মাঝি',
      title_banglish: ['padma nadir majhi', 'padmanadir majhi', 'podda nodir majhi', 'padma nodir majhi'],
      author_bn: 'মানিক বন্দ্যোপাধ্যায়',
      author_banglish: ['manik bandopadhyay', 'manik bandyopadhyay', 'manik bondopadhyay'],
      publisher_bn: 'কথাপ্রকাশ',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 168,
      year: 1936,
      language_bn: 'বাংলা',
      mrp: 280,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 4,
      cover_palette: 'cover-indigo',
      cover_image: null,
      summary_bn: 'পদ্মাপাড়ের কেতুপুর গ্রামের জেলে কুবের, কপিলা ও রহস্যময় হোসেন মিয়ার জীবনসংগ্রাম ও ময়নাদ্বীপের স্বপ্নের অনবদ্য সাহিত্যিক দলিল।'
    },
    {
      id: 5,
      slug: 'nondito-noroke',
      title_bn: 'নন্দিত নরকে',
      title_banglish: ['nondito noroke', 'nandita narake', 'nondito naroke'],
      author_bn: 'হুমায়ূন আহমেদ',
      author_banglish: ['humayun ahmed', 'humayun ahmad', 'humayon ahmed'],
      publisher_bn: 'অন্যপ্রকাশ',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 96,
      year: 1972,
      language_bn: 'বাংলা',
      mrp: 250,
      sale_discount_percent: 15,
      can_buy_new: true,
      available_copies: 3,
      cover_palette: 'cover-slate',
      cover_image: null,
      summary_bn: 'মধ্যবিত্ত এক বাঙালি পরিবারের নিঃশব্দ বেদনা, মমতা ও অপ্রত্যাশিত ট্র্যাজেডির গল্প—যে উপন্যাসের মাধ্যমে বাংলা কথাসাহিত্যে হুমায়ূন আহমেদের আবির্ভাব।'
    },
    {
      id: 6,
      slug: 'opekkha',
      title_bn: 'অপেক্ষা',
      title_banglish: ['opekkha', 'apekkha', 'opekha', 'apekha'],
      author_bn: 'হুমায়ূন আহমেদ',
      author_banglish: ['humayun ahmed', 'humayun ahmad', 'humayon ahmed'],
      publisher_bn: 'অন্যপ্রকাশ',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 216,
      year: 1997,
      language_bn: 'বাংলা',
      mrp: 340,
      sale_discount_percent: 15,
      can_buy_new: true,
      available_copies: 2,
      cover_palette: 'cover-plum',
      cover_image: null,
      summary_bn: 'হঠাৎ হারিয়ে যাওয়া হাসানের জন্য সুরাইয়া, ইমন ও সুপ্রভার দীর্ঘ প্রতীক্ষা আর জীবনের অনিবার্য বাঁকবদলের হৃদয়স্পর্শী উপন্যাস।'
    },
    {
      id: 7,
      slug: 'golpoguchho',
      title_bn: 'গল্পগুচ্ছ',
      title_banglish: ['golpoguchho', 'galpaguchha', 'golpo guchho', 'golpoguccho'],
      author_bn: 'রবীন্দ্রনাথ ঠাকুর',
      author_banglish: ['rabindranath tagore', 'robindronath thakur', 'tagore', 'rabindranath'],
      publisher_bn: 'বিশ্বসাহিত্য কেন্দ্র',
      category_slug: 'chotogolpo',
      category_bn: 'ছোটগল্প',
      pages: 812,
      year: 1900,
      language_bn: 'বাংলা',
      mrp: 780,
      sale_discount_percent: 25,
      can_buy_new: true,
      available_copies: 2,
      cover_palette: 'cover-ochre',
      cover_image: null,
      summary_bn: 'পোস্টমাস্টার, কাবুলিওয়ালা, ছুটি, শাস্তি ও স্ত্রীর পত্রসহ রবীন্দ্রনাথ ঠাকুরের কালজয়ী ছোটগল্পসমূহের অখণ্ড সংস্করণ।'
    },
    {
      id: 8,
      slug: 'khowabnama',
      title_bn: 'খোয়াবনামা',
      title_banglish: ['khowabnama', 'khoabnama', 'khawabnama', 'khowab nama'],
      author_bn: 'আখতারুজ্জামান ইলিয়াস',
      author_banglish: ['akhtaruzzaman elias', 'akhtaruzzaman ilias', 'elias'],
      publisher_bn: 'মাওলা ব্রাদার্স',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 408,
      year: 1996,
      language_bn: 'বাংলা',
      mrp: 620,
      sale_discount_percent: 18,
      can_buy_new: true,
      available_copies: 1,
      cover_palette: 'cover-charcoal',
      cover_image: null,
      summary_bn: 'তেভাগা আন্দোলন, দেশভাগ ও উত্তরবঙ্গের কাৎলাহার বিলের লোকস্মৃতি ও স্বপ্নের আখ্যানে নির্মিত অনন্য মহাকাব্যিক উপন্যাস।'
    },
    {
      id: 9,
      slug: 'ekattorer-dinguli',
      title_bn: 'একাত্তরের দিনগুলি',
      title_banglish: ['ekattorer dinguli', 'ekattorer din guli', '71 er dinguli', 'ekattor'],
      author_bn: 'জাহানারা ইমাম',
      author_banglish: ['jahanara imam', 'jahanara emam'],
      publisher_bn: 'সন্ধানী প্রকাশনী',
      category_slug: 'itihas-muktijuddho',
      category_bn: 'ইতিহাস ও মুক্তিযুদ্ধ',
      pages: 312,
      year: 1986,
      language_bn: 'বাংলা',
      mrp: 450,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 3,
      cover_palette: 'cover-indigo',
      cover_image: null,
      summary_bn: '১৯৭১ সালের মার্চ থেকে ডিসেম্বর—অবরুদ্ধ ঢাকায় মুক্তিযুদ্ধ, গেরিলা প্রতিরোধ ও শহীদ রুমীর স্মৃতিকে ঘিরে রচিত অসামান্য দিনলিপি।'
    },
    {
      id: 10,
      slug: 'osomapto-attojiboni',
      title_bn: 'অসমাপ্ত আত্মজীবনী',
      title_banglish: ['osomapto attojiboni', 'asamapta atmajibani', 'unfinished memoirs', 'attojiboni'],
      author_bn: 'শেখ মুজিবুর রহমান',
      author_banglish: ['sheikh mujibur rahman', 'sheikh mujib', 'bangabandhu'],
      publisher_bn: 'ইউপিএল (ইউনিভার্সিটি প্রেস লিমিটেড)',
      category_slug: 'attojiboni',
      category_bn: 'আত্মজীবনী',
      pages: 329,
      year: 2012,
      language_bn: 'বাংলা',
      mrp: 500,
      sale_discount_percent: 15,
      can_buy_new: true,
      available_copies: 2,
      cover_palette: 'cover-forest',
      cover_image: null,
      summary_bn: 'কারাগারের খাতায় লেখা ব্যক্তিগত ও রাজনৈতিক স্মৃতিকথা, যেখানে উঠে এসেছে উপমহাদেশের রাজনীতি, ভাষা আন্দোলন ও বাঙালির স্বাধিকার সংগ্রামের প্রাথমিক পর্ব।'
    },
    {
      id: 11,
      slug: 'aranyak',
      title_bn: 'আরণ্যক',
      title_banglish: ['aranyak', 'aronnok', 'aronyok', 'aronyak'],
      author_bn: 'বিভূতিভূষণ বন্দ্যোপাধ্যায়',
      author_banglish: ['bibhutibhushan bandyopadhyay', 'bibhutibhushan', 'bibhuti bhushan'],
      publisher_bn: 'প্রথমা প্রকাশন',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 256,
      year: 1939,
      language_bn: 'বাংলা',
      mrp: 360,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 3,
      cover_palette: 'cover-forest',
      cover_image: null,
      summary_bn: 'লবটুলিয়া ও নাড়া-বইহারের বিস্তীর্ণ অরণ্যপ্রকৃতি, প্রান্তিক মানুষ ও সভ্যতার আগ্রাসনের বেদনা নিয়ে বিভূতিভূষণের গীতিকাব্যিক উপন্যাস।'
    },
    {
      id: 12,
      slug: 'shonkhonil-karagar',
      title_bn: 'শঙ্খনীল কারাগার',
      title_banglish: ['shonkhonil karagar', 'shankhanil karagar', 'sonkhonil karagar'],
      author_bn: 'হুমায়ূন আহমেদ',
      author_banglish: ['humayun ahmed', 'humayun ahmad'],
      publisher_bn: 'অন্যপ্রকাশ',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 112,
      year: 1973,
      language_bn: 'বাংলা',
      mrp: 260,
      sale_discount_percent: 15,
      can_buy_new: false,
      available_copies: 1,
      cover_palette: 'cover-slate',
      cover_image: null,
      summary_bn: 'খোকা, রাবেয়া, রুনু ও মন্টুদের ঘিরে ঢাকার এক মধ্যবিত্ত পরিবারের গভীর ভালোবাসা, অপূর্ণতা ও সংসারের চিরন্তন গল্প।'
    },
    {
      id: 13,
      slug: 'kobi',
      title_bn: 'কবি',
      title_banglish: ['kobi', 'kabi', 'kobi tarashankar'],
      author_bn: 'তারাশঙ্কর বন্দ্যোপাধ্যায়',
      author_banglish: ['tarashankar bandyopadhyay', 'tarashankar', 'tarasankar'],
      publisher_bn: 'ঐতিহ্য',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 224,
      year: 1942,
      language_bn: 'বাংলা',
      mrp: 350,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 2,
      cover_palette: 'cover-terracotta',
      cover_image: null,
      summary_bn: 'ডোম বংশে জন্ম নেওয়া কবিয়াল নিতাইচরণের কবিসত্তা, ঠাকুরঝি ও বসনের প্রতি গভীর অনুরাগ আর জীবনের ক্ষণস্থায়িত্বের অসামান্য উপাখ্যান।'
    },
    {
      id: 14,
      slug: 'titas-ekti-nodir-nam',
      title_bn: 'তিতাস একটি নদীর নাম',
      title_banglish: ['titas ekti nodir nam', 'titas ekti nadir naam', 'titas', 'titas nodi'],
      author_bn: 'অদ্বৈত মল্লবর্মণ',
      author_banglish: ['adwaita mallabarman', 'odwoito mollobormon', 'advaita mallabarman'],
      publisher_bn: 'কথাপ্রকাশ',
      category_slug: 'uponyas',
      category_bn: 'উপন্যাস',
      pages: 288,
      year: 1956,
      language_bn: 'বাংলা',
      mrp: 420,
      sale_discount_percent: 18,
      can_buy_new: true,
      available_copies: 2,
      cover_palette: 'cover-ochre',
      cover_image: null,
      summary_bn: 'তিতাস নদীতীরের মালো সম্প্রদায়ের সংস্কৃতি, গান, উৎসব, জীবিকা ও ধীরে ধীরে শুকিয়ে যাওয়া নদীর সাথে এক জনগোষ্ঠীর ভাঙনের মহাকাব্য।'
    },
    {
      id: 15,
      slug: 'sanjhbatir-rupkothara',
      title_bn: 'সাঁঝবাতির রূপকথারা',
      title_banglish: ['sanjhbatir rupkothara', 'sajhbatir rupkothara', 'sanjhbati', 'sajhbati'],
      author_bn: 'জয় গোস্বামী',
      author_banglish: ['joy goswami', 'jay goswami', 'joi goswami'],
      publisher_bn: 'আনন্দ পাবলিশার্স',
      category_slug: 'kobita',
      category_bn: 'কবিতা',
      pages: 144,
      year: 1998,
      language_bn: 'বাংলা',
      mrp: 300,
      sale_discount_percent: 15,
      can_buy_new: false,
      available_copies: 2,
      cover_palette: 'cover-plum',
      cover_image: null,
      summary_bn: 'অদ্ভুত ছন্দ, কল্পনা ও নাগরিক একাকিত্বের সুরে বোনা জয় গোস্বামীর অন্যতম জনপ্রিয় কাব্যোপন্যাস ও কবিতার সংকলন।'
    },
    {
      id: 16,
      slug: 'bonolota-sen',
      title_bn: 'বনলতা সেন',
      title_banglish: ['bonolota sen', 'banalata sen', 'bonolota', 'jibanananda'],
      author_bn: 'জীবনানন্দ দাশ',
      author_banglish: ['jibanananda das', 'jibonanondo dash', 'jibanananda dash'],
      publisher_bn: 'বেঙ্গল পাবলিকেশন্স',
      category_slug: 'kobita',
      category_bn: 'কবিতা',
      pages: 96,
      year: 1942,
      language_bn: 'বাংলা',
      mrp: 220,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 4,
      cover_palette: 'cover-parchment',
      cover_image: null,
      summary_bn: 'হাজার বছর ধরে পথ হাঁটা ক্লান্ত মানুষের দু-দণ্ড শান্তির অনুসন্ধান—আধুনিক বাংলা কবিতার সবচেয়ে স্মরণীয় কাব্যগ্রন্থ।'
    },
    {
      id: 17,
      slug: 'nineteen-eighty-four-bn',
      title_bn: '১৯৮৪ (অনুবাদ)',
      title_banglish: ['1984', 'nineteen eighty four', 'unishsho churashi', 'big brother'],
      author_bn: 'জর্জ অরওয়েল',
      author_banglish: ['george orwell', 'orwell', 'jorj orwel'],
      publisher_bn: 'বাতিঘর',
      category_slug: 'onubad',
      category_bn: 'অনুবাদ সাহিত্য',
      pages: 336,
      year: 1949,
      language_bn: 'বাংলা (অনুবাদ)',
      mrp: 440,
      sale_discount_percent: 22,
      can_buy_new: true,
      available_copies: 2,
      cover_palette: 'cover-charcoal',
      cover_image: null,
      summary_bn: 'সর্বগ্রাসী নজরদারি, সত্যের বিকৃতি ও ব্যক্তিস্বাধীনতার লড়াই নিয়ে জর্জ অরওয়েলের চিরায়ত ডিস্টোপিয়ান উপন্যাসের প্রাঞ্জল বাংলা অনুবাদ।'
    },
    {
      id: 18,
      slug: 'the-alchemist-bn',
      title_bn: 'দ্যা অ্যালকেমিস্ট (অনুবাদ)',
      title_banglish: ['the alchemist', 'alchemist', 'alkemist', 'dya alchemist'],
      author_bn: 'পাউলো কোয়েলহো',
      author_banglish: ['paulo coelho', 'paulo koyelho', 'coelho'],
      publisher_bn: 'সন্দেশ প্রকাশনী',
      category_slug: 'onubad',
      category_bn: 'অনুবাদ সাহিত্য',
      pages: 192,
      year: 1988,
      language_bn: 'বাংলা (অনুবাদ)',
      mrp: 310,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 3,
      cover_palette: 'cover-ochre',
      cover_image: null,
      summary_bn: 'আন্দালুসিয়ার মেষপালক সান্তিয়াগোর স্বপ্নের সন্ধানে মিসরের পিরামিড অভিমুখে যাত্রা এবং আত্ম-অন্বেষণের রূপকথা।'
    },
    {
      id: 19,
      slug: 'sapiens-bn',
      title_bn: 'সেপিয়েন্স (অনুবাদ)',
      title_banglish: ['sapiens', 'a brief history of humankind', 'sepiens', 'sapiens bangla'],
      author_bn: 'ইউভাল নোয়া হারারি',
      author_banglish: ['yuval noah harari', 'harari', 'yuval harari'],
      publisher_bn: 'প্রথমা প্রকাশন',
      category_slug: 'biggan-chinta',
      category_bn: 'বিজ্ঞান ও চিন্তা',
      pages: 496,
      year: 2011,
      language_bn: 'বাংলা (অনুবাদ)',
      mrp: 680,
      sale_discount_percent: 25,
      can_buy_new: true,
      available_copies: 1,
      cover_palette: 'cover-indigo',
      cover_image: null,
      summary_bn: 'প্রস্তর যুগ থেকে আধুনিক সভ্যতা—মানবজাতির বিবর্তন, জ্ঞানবিপ্লব, কৃষি ও বিজ্ঞানের সংক্ষিপ্ত ইতিহাস।'
    },
    {
      id: 20,
      slug: 'cosmos-bn',
      title_bn: 'কসমস (অনুবাদ)',
      title_banglish: ['cosmos', 'kosmos', 'carl sagan cosmos'],
      author_bn: 'কার্ল সাগান',
      author_banglish: ['carl sagan', 'karl sagan', 'sagan'],
      publisher_bn: 'আদর্শ',
      category_slug: 'biggan-chinta',
      category_bn: 'বিজ্ঞান ও চিন্তা',
      pages: 432,
      year: 1980,
      language_bn: 'বাংলা (অনুবাদ)',
      mrp: 590,
      sale_discount_percent: 20,
      can_buy_new: true,
      available_copies: 0,
      cover_palette: 'cover-slate',
      cover_image: null,
      summary_bn: 'মহাবিশ্বের উৎপত্তি, নক্ষত্র, গ্রহ-উপগ্রহ ও মানবসভ্যতার মহাজাগতিক অবস্থান নিয়ে কার্ল সাগানের বিখ্যাত বিজ্ঞানগ্রন্থের বাংলা অনুবাদ।'
    }
  ];

  // Compute discounted sale_price cleanly for every book
  const BOOKS = RAW_BOOKS.map(function (b) {
    const salePrice = Math.round((b.mrp * (100 - b.sale_discount_percent)) / 100);
    return Object.assign({}, b, { sale_price: salePrice });
  });

  /* ------------------------------------------------------------------------
     3. DONORS (12 Realistic Bangladeshi Donors across 10+ Districts)
        Every donor's total_books & total_value match donated_books[] exactly.
     ------------------------------------------------------------------------ */
  const RAW_DONORS = [
    {
      id: 'd-01',
      name_bn: 'তানভীর আহমেদ চৌধুরী',
      district_bn: 'ঢাকা',
      joined_date_bn: '১৪ মার্চ ২০২৪',
      donated_books: [
        { title_bn: 'চিলেকোঠার সেপাই', author_bn: 'আখতারুজ্জামান ইলিয়াস', mrp: 550, condition_bn: 'নতুনের মতো', donated_date_bn: '১৪ মার্চ ২০২৪', cover_palette: 'cover-terracotta' },
        { title_bn: 'খোয়াবনামা', author_bn: 'আখতারুজ্জামান ইলিয়াস', mrp: 620, condition_bn: 'ভালো', donated_date_bn: '১৪ মার্চ ২০২৪', cover_palette: 'cover-charcoal' },
        { title_bn: 'যদ্যপি আমার গুরু', author_bn: 'আহমদ ছফা', mrp: 320, condition_bn: 'নতুনের মতো', donated_date_bn: '১৪ মার্চ ২০২৪', cover_palette: 'cover-forest' },
        { title_bn: 'গাভী বিত্তান্ত', author_bn: 'আহমদ ছফা', mrp: 260, condition_bn: 'ভালো', donated_date_bn: '১৯ আগস্ট ২০২৪', cover_palette: 'cover-slate' },
        { title_bn: 'একাত্তরের দিনগুলি', author_bn: 'জাহানারা ইমাম', mrp: 450, condition_bn: 'নতুনের মতো', donated_date_bn: '১৯ আগস্ট ২০২৪', cover_palette: 'cover-indigo' },
        { title_bn: 'পুতুলনাচের ইতিকথা', author_bn: 'মানিক বন্দ্যোপাধ্যায়', mrp: 380, condition_bn: 'ভালো', donated_date_bn: '১৯ আগস্ট ২০২৪', cover_palette: 'cover-parchment' },
        { title_bn: 'সেপিয়েন্স (অনুবাদ)', author_bn: 'ইউভাল নোয়া হারারি', mrp: 680, condition_bn: 'নতুনের মতো', donated_date_bn: '০৫ জানুয়ারী ২০২৫', cover_palette: 'cover-indigo' },
        { title_bn: 'আরণ্যক', author_bn: 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', mrp: 360, condition_bn: 'ভালো', donated_date_bn: '০৫ জানুয়ারী ২০২৫', cover_palette: 'cover-forest' },
        { title_bn: 'তিতাস একটি নদীর নাম', author_bn: 'অদ্বৈত মল্লবর্মণ', mrp: 420, condition_bn: 'ভালো', donated_date_bn: '০৫ জানুয়ারী ২০২৫', cover_palette: 'cover-ochre' }
      ]
    },
    {
      id: 'd-02',
      name_bn: 'নুসরাত জাহান মিম',
      district_bn: 'চট্টগ্রাম',
      joined_date_bn: '২২ মে ২০২৪',
      donated_books: [
        { title_bn: 'গল্পগুচ্ছ', author_bn: 'রবীন্দ্রনাথ ঠাকুর', mrp: 780, condition_bn: 'নতুনের মতো', donated_date_bn: '২২ মে ২০২৪', cover_palette: 'cover-ochre' },
        { title_bn: 'শেষের কবিতা', author_bn: 'রবীন্দ্রনাথ ঠাকুর', mrp: 240, condition_bn: 'ভালো', donated_date_bn: '২২ মে ২০২৪', cover_palette: 'cover-parchment' },
        { title_bn: 'বনলতা সেন', author_bn: 'জীবনানন্দ দাশ', mrp: 220, condition_bn: 'নতুনের মতো', donated_date_bn: '২২ মে ২০২৪', cover_palette: 'cover-parchment' },
        { title_bn: 'সাঁঝবাতির রূপকথারা', author_bn: 'জয় গোস্বামী', mrp: 300, condition_bn: 'ভালো', donated_date_bn: '১১ নভেম্বর ২০২৪', cover_palette: 'cover-plum' },
        { title_bn: 'অপেক্ষা', author_bn: 'হুমায়ূন আহমেদ', mrp: 340, condition_bn: 'নতুনের মতো', donated_date_bn: '১১ নভেম্বর ২০২৪', cover_palette: 'cover-plum' },
        { title_bn: 'নন্দিত নরকে', author_bn: 'হুমায়ূন আহমেদ', mrp: 250, condition_bn: 'ভালো', donated_date_bn: '১১ নভেম্বর ২০২৪', cover_palette: 'cover-slate' },
        { title_bn: 'কবি', author_bn: 'তারাশঙ্কর বন্দ্যোপাধ্যায়', mrp: 350, condition_bn: 'ভালো', donated_date_bn: '১১ নভেম্বর ২০২৪', cover_palette: 'cover-terracotta' },
        { title_bn: 'দ্যা অ্যালকেমিস্ট (অনুবাদ)', author_bn: 'পাউলো কোয়েলহো', mrp: 310, condition_bn: 'নতুনের মতো', donated_date_bn: '১১ নভেম্বর ২০২৪', cover_palette: 'cover-ochre' }
      ]
    },
    {
      id: 'd-03',
      name_bn: 'মাহমুদুল হাসান সিদ্দিকী',
      district_bn: 'রাজশাহী',
      joined_date_bn: '০৮ জুন ২০২৪',
      donated_books: [
        { title_bn: '১৯৮৪ (অনুবাদ)', author_bn: 'জর্জ অরওয়েল', mrp: 440, condition_bn: 'নতুনের মতো', donated_date_bn: '০৮ জুন ২০২৪', cover_palette: 'cover-charcoal' },
        { title_bn: 'অ্যানিম্যাল ফার্ম (অনুবাদ)', author_bn: 'জর্জ অরওয়েল', mrp: 220, condition_bn: 'ভালো', donated_date_bn: '০৮ জুন ২০২৪', cover_palette: 'cover-slate' },
        { title_bn: 'কসমস (অনুবাদ)', author_bn: 'কার্ল সাগান', mrp: 590, condition_bn: 'নতুনের মতো', donated_date_bn: '০৮ জুন ২০২৪', cover_palette: 'cover-indigo' },
        { title_bn: 'অসমাপ্ত আত্মজীবনী', author_bn: 'শেখ মুজিবুর রহমান', mrp: 500, condition_bn: 'নতুনের মতো', donated_date_bn: '১৮ অক্টোবর ২০২৪', cover_palette: 'cover-forest' },
        { title_bn: 'বাঙালির ইতিহাস (আদিপর্ব)', author_bn: 'নীহাররঞ্জন রায়', mrp: 850, condition_bn: 'ভালো', donated_date_bn: '১৮ অক্টোবর ২০২৪', cover_palette: 'cover-terracotta' },
        { title_bn: 'পদ্মানদীর মাঝি', author_bn: 'মানিক বন্দ্যোপাধ্যায়', mrp: 280, condition_bn: 'ভালো', donated_date_bn: '১৮ অক্টোবর ২০২৪', cover_palette: 'cover-indigo' },
        { title_bn: 'লালসালু', author_bn: 'সৈয়দ ওয়ালীউল্লাহ', mrp: 230, condition_bn: 'পড়ার যোগ্য', donated_date_bn: '১৮ অক্টোবর ২০২৪', cover_palette: 'cover-ochre' }
      ]
    },
    {
      id: 'd-04',
      name_bn: 'ফারজানা আক্তার',
      district_bn: 'সিলেট',
      joined_date_bn: '১৯ জুলাই ২০২৪',
      donated_books: [
        { title_bn: 'শঙ্খনীল কারাগার', author_bn: 'হুমায়ূন আহমেদ', mrp: 260, condition_bn: 'ভালো', donated_date_bn: '১৯ জুলাই ২০২৪', cover_palette: 'cover-slate' },
        { title_bn: 'জোছনা ও জননীর গল্প', author_bn: 'হুমায়ূন আহমেদ', mrp: 650, condition_bn: 'নতুনের মতো', donated_date_bn: '১৯ জুলাই ২০২৪', cover_palette: 'cover-forest' },
        { title_bn: 'পথের পাঁচালী', author_bn: 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', mrp: 380, condition_bn: 'ভালো', donated_date_bn: '১৯ জুলাই ২০২৪', cover_palette: 'cover-ochre' },
        { title_bn: 'অপরাজিত', author_bn: 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', mrp: 480, condition_bn: 'ভালো', donated_date_bn: '১২ ডিসেম্বর ২০২৪', cover_palette: 'cover-forest' },
        { title_bn: 'দৃষ্টিপ্রদীপ', author_bn: 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', mrp: 290, condition_bn: 'পড়ার যোগ্য', donated_date_bn: '১২ ডিসেম্বর ২০২৪', cover_palette: 'cover-parchment' },
        { title_bn: 'আদর্শ হিন্দু হোটেল', author_bn: 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', mrp: 270, condition_bn: 'ভালো', donated_date_bn: '১২ ডিসেম্বর ২০২৪', cover_palette: 'cover-terracotta' }
      ]
    },
    {
      id: 'd-05',
      name_bn: 'সাদমান সাকিব',
      district_bn: 'ঢাকা',
      joined_date_bn: '০৩ সেপ্টেম্বর ২০২৪',
      donated_books: [
        { title_bn: 'যদ্যপি আমার গুরু', author_bn: 'আহমদ ছফা', mrp: 320, condition_bn: 'নতুনের মতো', donated_date_bn: '০৩ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-forest' },
        { title_bn: 'বাঙালি মুসলমানের মন', author_bn: 'আহমদ ছফা', mrp: 360, condition_bn: 'নতুনের মতো', donated_date_bn: '০৩ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-charcoal' },
        { title_bn: 'অর্ধেক নারী অর্ধেক ঈশ্বরী', author_bn: 'আহমদ ছফা', mrp: 340, condition_bn: 'ভালো', donated_date_bn: '০৩ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-plum' },
        { title_bn: 'পুষ্প বৃক্ষ এবং বিহঙ্গ পুরাণ', author_bn: 'আহমদ ছফা', mrp: 240, condition_bn: 'ভালো', donated_date_bn: '০৩ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-forest' },
        { title_bn: 'ওঙ্কার', author_bn: 'আহমদ ছফা', mrp: 200, condition_bn: 'ভালো', donated_date_bn: '০৩ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-terracotta' },
        { title_bn: 'চাঁদের অমাবস্যা', author_bn: 'সৈয়দ ওয়ালীউল্লাহ', mrp: 260, condition_bn: 'নতুনের মতো', donated_date_bn: '০৩ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-indigo' }
      ]
    },
    {
      id: 'd-06',
      name_bn: 'রুবাইয়াত করিম',
      district_bn: 'খুলনা',
      joined_date_bn: '২৭ সেপ্টেম্বর ২০২৪',
      donated_books: [
        { title_bn: 'হাজার বছর ধরে', author_bn: 'জহির রায়হান', mrp: 220, condition_bn: 'ভালো', donated_date_bn: '২৭ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-ochre' },
        { title_bn: 'আরেক ফাল্গুন', author_bn: 'জহির রায়হান', mrp: 200, condition_bn: 'ভালো', donated_date_bn: '২৭ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-terracotta' },
        { title_bn: 'বরফ গলা নদী', author_bn: 'জহির রায়হান', mrp: 240, condition_bn: 'নতুনের মতো', donated_date_bn: '২৭ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-indigo' },
        { title_bn: 'একাত্তরের দিনগুলি', author_bn: 'জাহানারা ইমাম', mrp: 450, condition_bn: 'ভালো', donated_date_bn: '২৭ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-indigo' },
        { title_bn: 'মা', author_bn: 'আনিসুল হক', mrp: 350, condition_bn: 'নতুনের মতো', donated_date_bn: '২৭ সেপ্টেম্বর ২০২৪', cover_palette: 'cover-charcoal' }
      ]
    },
    {
      id: 'd-07',
      name_bn: 'আশরাফুল ইসলাম',
      district_bn: 'কুমিল্লা',
      joined_date_bn: '১৫ অক্টোবর ২০২৪',
      donated_books: [
        { title_bn: 'সেই সময়', author_bn: 'সুনীল গঙ্গোপাধ্যায়', mrp: 720, condition_bn: 'ভালো', donated_date_bn: '১৫ অক্টোবর ২০২৪', cover_palette: 'cover-terracotta' },
        { title_bn: 'প্রথম আলো', author_bn: 'সুনীল গঙ্গোপাধ্যায়', mrp: 780, condition_bn: 'নতুনের মতো', donated_date_bn: '১৫ অক্টোবর ২০২৪', cover_palette: 'cover-ochre' },
        { title_bn: 'পূর্ব-পশ্চিম', author_bn: 'সুনীল গঙ্গোপাধ্যায়', mrp: 820, condition_bn: 'ভালো', donated_date_bn: '১৫ অক্টোবর ২০২৪', cover_palette: 'cover-slate' },
        { title_bn: 'কাকাবাবু সমগ্র (১ম খণ্ড)', author_bn: 'সুনীল গঙ্গোপাধ্যায়', mrp: 540, condition_bn: 'ভালো', donated_date_bn: '১৫ অক্টোবর ২০২৪', cover_palette: 'cover-forest' },
        { title_bn: 'অরণ্যের দিনরাত্রি', author_bn: 'সুনীল গঙ্গোপাধ্যায়', mrp: 260, condition_bn: 'ভালো', donated_date_bn: '১৫ অক্টোবর ২০২৪', cover_palette: 'cover-parchment' }
      ]
    },
    {
      id: 'd-08',
      name_bn: 'সুমাইয়া রহমান',
      district_bn: 'বগুড়া',
      joined_date_bn: '০৪ নভেম্বর ২০২৪',
      donated_books: [
        { title_bn: 'সাতকাহন', author_bn: 'সমরেশ মজুমদার', mrp: 680, condition_bn: 'নতুনের মতো', donated_date_bn: '০৪ নভেম্বর ২০২৪', cover_palette: 'cover-plum' },
        { title_bn: 'উত্তরাধিকার', author_bn: 'সমরেশ মজুমদার', mrp: 450, condition_bn: 'ভালো', donated_date_bn: '০৪ নভেম্বর ২০২৪', cover_palette: 'cover-indigo' },
        { title_bn: 'কালবেলা', author_bn: 'সমরেশ মজুমদার', mrp: 480, condition_bn: 'ভালো', donated_date_bn: '০৪ নভেম্বর ২০২৪', cover_palette: 'cover-charcoal' },
        { title_bn: 'কালপুরুষ', author_bn: 'সমরেশ মজুমদার', mrp: 520, condition_bn: 'ভালো', donated_date_bn: '০৪ নভেম্বর ২০২৪', cover_palette: 'cover-slate' }
      ]
    },
    {
      id: 'd-09',
      name_bn: 'নাফিস ইকবাল',
      district_bn: 'বরিশাল',
      joined_date_bn: '২৯ নভেম্বর ২০২৪',
      donated_books: [
        { title_bn: 'বনলতা সেন', author_bn: 'জীবনানন্দ দাশ', mrp: 220, condition_bn: 'নতুনের মতো', donated_date_bn: '২৯ নভেম্বর ২০২৪', cover_palette: 'cover-parchment' },
        { title_bn: 'রূপসী বাংলা', author_bn: 'জীবনানন্দ দাশ', mrp: 240, condition_bn: 'নতুনের মতো', donated_date_bn: '২৯ নভেম্বর ২০২৪', cover_palette: 'cover-forest' },
        { title_bn: 'ধূসর পাণ্ডুলিপি', author_bn: 'জীবনানন্দ দাশ', mrp: 250, condition_bn: 'ভালো', donated_date_bn: '২৯ নভেম্বর ২০২৪', cover_palette: 'cover-slate' },
        { title_bn: 'মাল্যবান', author_bn: 'জীবনানন্দ দাশ', mrp: 310, condition_bn: 'ভালো', donated_date_bn: '২৯ নভেম্বর ২০২৪', cover_palette: 'cover-ochre' }
      ]
    },
    {
      id: 'd-10',
      name_bn: 'মেহেদী হাসান রনি',
      district_bn: 'ময়মনসিংহ',
      joined_date_bn: '১৪ ডিসেম্বর ২০২৪',
      donated_books: [
        { title_bn: 'দেশে বিদেশে', author_bn: 'সৈয়দ মুজতবা আলী', mrp: 420, condition_bn: 'নতুনের মতো', donated_date_bn: '১৪ ডিসেম্বর ২০২৪', cover_palette: 'cover-ochre' },
        { title_bn: 'শবনম', author_bn: 'সৈয়দ মুজতবা আলী', mrp: 320, condition_bn: 'ভালো', donated_date_bn: '১৪ ডিসেম্বর ২০২৪', cover_palette: 'cover-plum' },
        { title_bn: 'চাচা কাহিনী', author_bn: 'সৈয়দ মুজতবা আলী', mrp: 300, condition_bn: 'ভালো', donated_date_bn: '১৪ ডিসেম্বর ২০২৪', cover_palette: 'cover-terracotta' },
        { title_bn: 'পঞ্চতন্ত্র', author_bn: 'সৈয়দ মুজতবা আলী', mrp: 350, condition_bn: 'ভালো', donated_date_bn: '১৪ ডিসেম্বর ২০২৪', cover_palette: 'cover-forest' }
      ]
    },
    {
      id: 'd-11',
      name_bn: 'অর্পিতা সেনগুপ্ত',
      district_bn: 'গাজীপুর',
      joined_date_bn: '০৯ জানুয়ারী ২০২৫',
      donated_books: [
        { title_bn: 'চোখের বালি', author_bn: 'রবীন্দ্রনাথ ঠাকুর', mrp: 340, condition_bn: 'নতুনের মতো', donated_date_bn: '০৯ জানুয়ারী ২০২৫', cover_palette: 'cover-parchment' },
        { title_bn: 'গোরা', author_bn: 'রবীন্দ্রনাথ ঠাকুর', mrp: 480, condition_bn: 'ভালো', donated_date_bn: '০৯ জানুয়ারী ২০২৫', cover_palette: 'cover-indigo' },
        { title_bn: 'ঘরে-বাইরে', author_bn: 'রবীন্দ্রনাথ ঠাকুর', mrp: 320, condition_bn: 'ভালো', donated_date_bn: '০৯ জানুয়ারী ২০২৫', cover_palette: 'cover-terracotta' }
      ]
    },
    {
      id: 'd-12',
      name_bn: 'ইমরান হোসেন নাবিল',
      district_bn: 'চট্টগ্রাম',
      joined_date_bn: '২৪ জানুয়ারী ২০২৫',
      donated_books: [
        { title_bn: 'সোফির জগৎ (অনুবাদ)', author_bn: 'ইয়স্তাইন গার্ডার', mrp: 640, condition_bn: 'নতুনের মতো', donated_date_bn: '২৪ জানুয়ারী ২০২৫', cover_palette: 'cover-indigo' },
        { title_bn: 'দ্যা অ্যালকেমিস্ট (অনুবাদ)', author_bn: 'পাউলো কোয়েলহো', mrp: 310, condition_bn: 'নতুনের মতো', donated_date_bn: '২৪ জানুয়ারী ২০২৫', cover_palette: 'cover-ochre' },
        { title_bn: 'কাইট রানার (অনুবাদ)', author_bn: 'খালেদ হোসেইনি', mrp: 420, condition_bn: 'ভালো', donated_date_bn: '২৪ জানুয়ারী ২০২৫', cover_palette: 'cover-slate' }
      ]
    }
  ];

  const DONORS = RAW_DONORS.map(function (d) {
    const totalBooks = d.donated_books.length;
    const totalValue = d.donated_books.reduce(function (sum, b) {
      return sum + (Number(b.mrp) || 0);
    }, 0);
    return Object.assign({}, d, {
      total_books: totalBooks,
      total_value: totalValue
    });
  });

  /* ------------------------------------------------------------------------
     4. BANGLADESH DISTRICTS (All 64 Districts in Bangla) & Dhaka Areas
     ------------------------------------------------------------------------ */
  const BANGLADESH_DIVISIONS = [
    'ঢাকা',
    'চট্টগ্রাম',
    'রাজশাহী',
    'খুলনা',
    'বরিশাল',
    'সিলেট',
    'রংপুর',
    'ময়মনসিংহ'
  ];

  const BANGLADESH_DISTRICTS = [
    // ঢাকা বিভাগ (১৩)
    'ঢাকা', 'গাজীপুর', 'নারায়ণগঞ্জ', 'নরসিংদী', 'মানিকগঞ্জ', 'মুন্সীগঞ্জ',
    'টাঙ্গাইল', 'কিশোরগঞ্জ', 'ফরিদপুর', 'গোপালগঞ্জ', 'মাদারীপুর', 'রাজবাড়ী', 'শরীয়তপুর',
    // চট্টগ্রাম বিভাগ (১১)
    'চট্টগ্রাম', 'কক্সবাজার', 'কুমিল্লা', 'ব্রাহ্মণবাড়িয়া', 'চাঁদপুর', 'ফেনী',
    'নোয়াখালী', 'লক্ষ্মীপুর', 'রাঙ্গামাটি', 'খাগড়াছড়ি', 'বান্দরবান',
    // রাজশাহী বিভাগ (৮)
    'রাজশাহী', 'বগুড়া', 'পাবনা', 'সিরাজগঞ্জ', 'নাটোর', 'নওগাঁ', 'চাঁপাইনবাবগঞ্জ', 'জয়পুরহাট',
    // খুলনা বিভাগ (১০)
    'খুলনা', 'যশোর', 'সাতক্ষীরা', 'বাগেরহাট', 'কুষ্টিয়া', 'ঝিনাইদহ', 'মাগুরা', 'নড়াইল', 'চুয়াডাঙ্গা', 'মেহেরপুর',
    // বরিশাল বিভাগ (৬)
    'বরিশাল', 'পটুয়াখালী', 'ভোলা', 'পিরোজপুর', 'বরগুনা', 'ঝালকাঠি',
    // সিলেট বিভাগ (৪)
    'সিলেট', 'মৌলভীবাজার', 'হবিগঞ্জ', 'সুনামগঞ্জ',
    // রংপুর বিভাগ (৮)
    'রংপুর', 'দিনাজপুর', 'কুড়িগ্রাম', 'লালমনিরহাট', 'নীলফামারী', 'গাইবান্ধা', 'ঠাকুরগাঁও', 'পঞ্চগড়',
    // ময়মনসিংহ বিভাগ (৪)
    'ময়মনসিংহ', 'জামালপুর', 'নেত্রকোনা', 'শেরপুর'
  ];

  const DHAKA_INSIDE_AREAS = [
    'ধানমন্ডি', 'মোহাম্মদপুর', 'মিরপুর', 'উত্তরা', 'বনানী', 'গুলশান', 'বারিধারা',
    'বসুন্ধরা আবাসিক এলাকা', 'বাড্ডা', 'রামপুরা', 'বনশ্রী', 'খিলগাঁও', 'মালিবাগ',
    'মগবাজার', 'মতিঝিল', 'পল্টন', 'শাহবাগ', 'নীলক্ষেত', 'আজিমপুর', 'লালবাগ',
    'ওয়ারী', 'যাত্রাবাড়ী', 'শ্যামলী', 'কলাবাগান', 'ফার্মগেট', 'তেজগাঁও', 'কাফরুল', 'পল্লবী'
  ];

  /* ------------------------------------------------------------------------
     5. PAYMENT METHODS (Dummy MFS Numbers for Prototype)
     ------------------------------------------------------------------------ */
  const PAYMENT_METHODS = [
    {
      id: 'bkash',
      name_bn: 'বিকাশ',
      type_bn: 'মার্চেন্ট / সেন্ড মানি',
      account_number: '01711-000124',
      account_number_bn: '০১৭১১-০০০১২৪',
      instruction_bn: 'বিকাশ অ্যাপ থেকে সেন্ড মানি করে নিচে প্রেরকের নম্বর ও Transaction ID লিখুন।'
    },
    {
      id: 'nagad',
      name_bn: 'নগদ',
      type_bn: 'পার্সোনাল (সেন্ড মানি)',
      account_number: '01811-000248',
      account_number_bn: '০১৮১১-০০০২৪৮',
      instruction_bn: 'নগদ অ্যাপ থেকে সেন্ড মানি করে নিচে প্রেরকের নম্বর ও Transaction ID লিখুন।'
    },
    {
      id: 'rocket',
      name_bn: 'রকেট',
      type_bn: 'পার্সোনাল (সেন্ড মানি)',
      account_number: '01911-000369-7',
      account_number_bn: '০১৯১১-০০০৩৬৯-৭',
      instruction_bn: 'রকেট থেকে সেন্ড মানি করে নিচে প্রেরকের নম্বর ও Transaction ID লিখুন।'
    }
  ];

  /* ------------------------------------------------------------------------
     6. MOCK USERS (3 Switchable Preview Personas)
     ------------------------------------------------------------------------ */
  const MOCK_USERS = {
    guest: {
      persona: 'guest',
      label_bn: 'অতিথি',
      logged_in: false,
      status: 'guest',
      status_bn: 'অতিথি পাঠক',
      name_bn: '',
      email: '',
      phone: '',
      district_bn: '',
      membership: null,
      stats: {
        lifetime_borrowed: 0,
        currently_held: 0,
        total_purchased_new: 0
      },
      activeLoan: null,
      loanHistory: [],
      purchasedHistory: [],
      savedBookIds: [],
      addresses: [],
      membershipApplication: null
    },

    pending_member: {
      persona: 'pending',
      label_bn: 'অপেক্ষমাণ সদস্য',
      logged_in: true,
      status: 'pending',
      status_bn: 'যাচাইকরণ অপেক্ষমাণ',
      name_bn: 'তাসনিম জাহান',
      email: 'tasnim.jahan@example.com',
      phone: '০১৮১৯-৬৭২৩১০',
      district_bn: 'চট্টগ্রাম',
      membership: {
        path: 'fund',
        path_bn: 'লাইব্রেরি উন্নয়ন তহবিল',
        contribution_bdt: 1000,
        borrow_limit_bdt: 1000,
        max_books: 5,
        validity_years: 3,
        start_date_bn: 'যাচাইয়ের পর সক্রিয় হবে',
        end_date_bn: '—'
      },
      stats: {
        lifetime_borrowed: 0,
        currently_held: 0,
        total_purchased_new: 0
      },
      activeLoan: null,
      loanHistory: [],
      purchasedHistory: [],
      savedBookIds: [1, 9],
      addresses: [
        {
          id: 'addr-p1',
          label_bn: 'বাসা',
          division_bn: 'চট্টগ্রাম',
          district_bn: 'চট্টগ্রাম',
          area_bn: 'নাসিরাবাদ',
          address_line_bn: 'রোড নং ৪, হাউস ১৬, নাসিরাবাদ হাউজিং সোসাইটি',
          phone: '০১৮১৯-৬৭২৩১০',
          is_default: true
        }
      ],
      membershipApplication: {
        id: 'APP-২০২৬-০১৯',
        path: 'fund',
        path_bn: 'লাইব্রেরি উন্নয়ন তহবিল',
        amount_bdt: 1000,
        payment_method_bn: 'বিকাশ',
        sender_phone: '০১৮১৯-৬৭২৩১০',
        trx_id: 'BKS9K42M8P',
        submitted_at_bn: '২২ ডিসেম্বর ২০২৬',
        status_bn: 'অ্যাডমিন যাচাইকরণ অপেক্ষমাণ'
      }
    },

    active_member: {
      persona: 'active',
      label_bn: 'সক্রিয় সদস্য',
      logged_in: true,
      status: 'active',
      status_bn: 'সক্রিয় সদস্য',
      name_bn: 'রাফিউল ইসলাম',
      email: 'rafiul.islam@example.com',
      phone: '০১৭১২-৪৫৮৯২০',
      district_bn: 'ঢাকা',
      membership: {
        path: 'donate',
        path_bn: 'বই প্রদান',
        contribution_bdt: 1500,
        borrow_limit_bdt: 1500,
        max_books: 5,
        validity_years: 3,
        start_date_bn: '১২ জানুয়ারী ২০২৫',
        end_date_bn: '১২ জানুয়ারী ২০২৮'
      },
      stats: {
        lifetime_borrowed: 9,
        currently_held: 2,
        total_purchased_new: 2
      },
      activeLoan: {
        order_id: 'SPH-২০২৬-০৪১২',
        ordered_date_bn: '০৮ ডিসেম্বর ২০২৬',
        due_date_bn: '০৭ জানুয়ারী ২০২৭',
        days_left: 14,
        step_index: 3, // 1: অর্ডার গৃহীত, 2: পথে আছে, 3: আপনার হাতে, 4: ফেরত পিকআপ, 5: সম্পন্ন
        status_bn: 'আপনার হাতে আছে',
        courier_bn: 'স্টেডফাস্ট কুরিয়ার · ট্র্যাকিং #SF-৮৪৯২১',
        courier_zone: 'dhaka_inside',
        service_fee_bdt: 1,
        courier_fee_bdt: 150,
        return_requested: false,
        return_pickup_info: null,
        renewal_requested: false,
        books: [
          { book_id: 1, title_bn: 'যদ্যপি আমার গুরু', author_bn: 'আহমদ ছফা', mrp: 320, sale_price: 256, can_buy_new: true, cover_palette: 'cover-forest' },
          { book_id: 9, title_bn: 'একাত্তরের দিনগুলি', author_bn: 'জাহানারা ইমাম', mrp: 450, sale_price: 360, can_buy_new: true, cover_palette: 'cover-indigo' }
        ]
      },
      // 7 completed past borrowed books (+ 2 currently held = 9 lifetime borrowed books)
      loanHistory: [
        { order_id: 'SPH-২০২৬-০৩৪০', book_id: 2, title_bn: 'চিলেকোঠার সেপাই', author_bn: 'আখতারুজ্জামান ইলিয়াস', borrowed_date_bn: '১৪ অক্টোবর ২০২৬', returned_date_bn: '০৯ নভেম্বর ২০২৬', status_bn: 'ফেরত সম্পন্ন' },
        { order_id: 'SPH-২০২৬-০৩৪০', book_id: 5, title_bn: 'নন্দিত নরকে', author_bn: 'হুমায়ূন আহমেদ', borrowed_date_bn: '১৪ অক্টোবর ২০২৬', returned_date_bn: '০৯ নভেম্বর ২০২৬', status_bn: 'ফেরত সম্পন্ন' },
        { order_id: 'SPH-২০২৬-০২১৫', book_id: 11, title_bn: 'আরণ্যক', author_bn: 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', borrowed_date_bn: '০৫ আগস্ট ২০২৬', returned_date_bn: '০১ সেপ্টেম্বর ২০২৬', status_bn: 'ফেরত সম্পন্ন' },
        { order_id: 'SPH-২০২৬-০২১৫', book_id: 17, title_bn: '১৯৮৪ (অনুবাদ)', author_bn: 'জর্জ অরওয়েল', borrowed_date_bn: '০৫ আগস্ট ২০২৬', returned_date_bn: '০১ সেপ্টেম্বর ২০২৬', status_bn: 'ফেরত সম্পন্ন' },
        { order_id: 'SPH-২০২৬-০১০৮', book_id: 4, title_bn: 'পদ্মানদীর মাঝি', author_bn: 'মানিক বন্দ্যোপাধ্যায়', borrowed_date_bn: '১০ মে ২০২৬', returned_date_bn: '০৪ জুন ২০২৬', status_bn: 'ফেরত সম্পন্ন' },
        { order_id: 'SPH-২০২৫-০৮৮৪', book_id: 14, title_bn: 'তিতাস একটি নদীর নাম', author_bn: 'অদ্বৈত মল্লবর্মণ', borrowed_date_bn: '১৮ ফেব্রুয়ারি ২০২৬', returned_date_bn: '১৬ মার্চ ২০২৬', status_bn: 'ফেরত সম্পন্ন' },
        { order_id: 'SPH-২০২৫-০৭১২', book_id: 16, title_bn: 'বনলতা সেন', author_bn: 'জীবনানন্দ দাশ', borrowed_date_bn: '২২ নভেম্বর ২০২৫', returned_date_bn: '১৮ ডিসেম্বর ২০২৫', status_bn: 'ফেরত সম্পন্ন' }
      ],
      // 2 past purchased new copies
      purchasedHistory: [
        { order_id: 'SPH-২০২৬-০৩৪০', book_id: 1, title_bn: 'যদ্যপি আমার গুরু (নতুন কপি)', author_bn: 'আহমদ ছফা', date_bn: '১৪ অক্টোবর ২০২৬', paid_bdt: 256, delivery_bdt: 0 },
        { order_id: 'SPH-২০২৬-০২১৫', book_id: 18, title_bn: 'দ্যা অ্যালকেমিস্ট (নতুন কপি)', author_bn: 'পাউলো কোয়েলহো', date_bn: '০৫ আগস্ট ২০২৬', paid_bdt: 248, delivery_bdt: 0 }
      ],
      savedBookIds: [2, 8, 19],
      addresses: [
        {
          id: 'addr-a1',
          label_bn: 'বাসা (ধানমন্ডি)',
          division_bn: 'ঢাকা',
          district_bn: 'ঢাকা',
          area_bn: 'ধানমন্ডি',
          address_line_bn: 'রোড ৯/এ, বাড়ি ৪২, ফ্ল্যাট ৩বি, ধানমন্ডি, ঢাকা-১২০৯',
          phone: '০১৭১২-৪৫৮৯২০',
          is_default: true
        },
        {
          id: 'addr-a2',
          label_bn: 'অফিস (কারওয়ান বাজার)',
          division_bn: 'ঢাকা',
          district_bn: 'ঢাকা',
          area_bn: 'তেজগাঁও',
          address_line_bn: '৫ম তলা, টিসিবি ভবন সংলগ্ন, কারওয়ান বাজার, ঢাকা-১২১৫',
          phone: '০১৭১২-৪৫৮৯২০',
          is_default: false
        }
      ],
      membershipApplication: null
    }
  };

  /* ------------------------------------------------------------------------
     Expose Globally (works directly in browser AND Node verification tests)
     ------------------------------------------------------------------------ */
  const SphotikData = {
    BUSINESS_RULES: BUSINESS_RULES,
    CATEGORIES: CATEGORIES,
    BOOKS: BOOKS,
    DONORS: DONORS,
    BANGLADESH_DIVISIONS: BANGLADESH_DIVISIONS,
    BANGLADESH_DISTRICTS: BANGLADESH_DISTRICTS,
    DHAKA_INSIDE_AREAS: DHAKA_INSIDE_AREAS,
    PAYMENT_METHODS: PAYMENT_METHODS,
    MOCK_USERS: MOCK_USERS
  };

  global.SphotikData = SphotikData;

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = SphotikData;
  }
})(typeof window !== 'undefined' ? window : globalThis);
