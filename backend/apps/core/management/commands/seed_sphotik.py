"""
Idempotent management command to seed SPHOTIK with authentic Bangladeshi
library categories, 20 books, demo users (admin, active_member, pending_member),
saved addresses, saved books, and sample book requests.
(Extended automatically in Step 5 & Step 8 when Donor and LoanOrder models land.)
"""

from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import DeliveryAddress, User
from apps.core.constants import PAYMENT_METHODS as DEFAULT_PAYMENT_METHODS
from apps.core.models import PaymentMethod
from apps.donations.models import DonatedBook, Donor
from apps.library.models import Book, BookRequest, Category, SavedBook
from apps.memberships.models import MembershipApplication

CATEGORIES_SEED = [
    (1, 'uponyas', 'উপন্যাস', 'Novel'),
    (2, 'probondho-dorshon', 'প্রবন্ধ ও দর্শন', 'Essays & Philosophy'),
    (3, 'itihas-muktijuddho', 'ইতিহাস ও মুক্তিযুদ্ধ', 'History & Liberation War'),
    (4, 'kobita', 'কবিতা', 'Poetry'),
    (5, 'onubad', 'অনুবাদ সাহিত্য', 'Translated Literature'),
    (6, 'attojiboni', 'আত্মজীবনী', 'Autobiography'),
    (7, 'chotogolpo', 'ছোটগল্প', 'Short Stories'),
    (8, 'biggan-chinta', 'বিজ্ঞান ও চিন্তা', 'Science & Thought'),
]

BOOKS_SEED = [
    {
        'slug': 'jodyopi-amar-guru',
        'title_bn': 'যদ্যপি আমার গুরু',
        'title_banglish': ['jodyopi amar guru', 'joddyopi amar guru', 'jodyopi', 'jodopi', 'jadapi amar guru'],
        'author_bn': 'আহমদ ছফা',
        'author_banglish': ['ahmad sofa', 'ahmad safa', 'ahmed sofa', 'ahmed chofa', 'ahmod chofa'],
        'publisher_bn': 'মাওলা ব্রাদার্স',
        'category_slug': 'probondho-dorshon',
        'pages': 136, 'year': 1998, 'language_bn': 'বাংলা',
        'mrp': 320, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 4, 'available_copies': 3,
        'cover_palette': 'cover-forest', 'is_featured': True,
        'summary_bn': 'জাতীয় অধ্যাপক আবদুর রাজ্জাকের সাথে আহমদ ছফার দীর্ঘ আলাপচারিতা, জ্ঞানচর্চা, ইতিহাসবোধ ও সমকালীন সমাজ-রাজনীতির তীক্ষ্ণ বিশ্লেষণ নিয়ে রচিত বাংলা সাহিত্যের অন্যতম শ্রেষ্ঠ স্মৃতিগদ্য।',
    },
    {
        'slug': 'chilekothar-sepai',
        'title_bn': 'চিলেকোঠার সেপাই',
        'title_banglish': ['chilekothar sepai', 'chilekotha', 'chileykothar sepai', 'sepai'],
        'author_bn': 'আখতারুজ্জামান ইলিয়াস',
        'author_banglish': ['akhtaruzzaman elias', 'akhtaruzzaman ilias', 'elias', 'akhteruzzaman elias'],
        'publisher_bn': 'ইউপিএল (ইউনিভার্সিটি প্রেস লিমিটেড)',
        'category_slug': 'uponyas',
        'pages': 344, 'year': 1986, 'language_bn': 'বাংলা',
        'mrp': 550, 'sale_discount_percent': 18, 'can_buy_new': True,
        'total_copies': 3, 'available_copies': 2,
        'cover_palette': 'cover-terracotta', 'is_featured': True,
        'summary_bn': 'উনসত্তরের গণঅভ্যুত্থানের উত্তাল দিনগুলোতে পুরান ঢাকা ও যমুনার চরের মানুষের সংগ্রাম, স্বপ্ন ও শ্রেণিচেতনার মহাকাব্যিক আখ্যান।',
    },
    {
        'slug': 'putulnacher-itikotha',
        'title_bn': 'পুতুলনাচের ইতিকথা',
        'title_banglish': ['putulnacher itikotha', 'putul nacher itikotha', 'putulnacher itikatha', 'putul nach'],
        'author_bn': 'মানিক বন্দ্যোপাধ্যায়',
        'author_banglish': ['manik bandopadhyay', 'manik bandyopadhyay', 'manik bondopadhyay'],
        'publisher_bn': 'ঐতিহ্য',
        'category_slug': 'uponyas',
        'pages': 272, 'year': 1936, 'language_bn': 'বাংলা',
        'mrp': 380, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 2, 'available_copies': 0,
        'cover_palette': 'cover-parchment', 'is_featured': True,
        'summary_bn': 'গাওদিয়া গ্রামের চিকিৎসক শশী, কুসুম ও পরানের জীবনবোধ, অদৃষ্টবাদ ও মানবমনের জটিল টানাপোড়েন নিয়ে মানিক বন্দ্যোপাধ্যায়ের কালজয়ী উপন্যাস।',
    },
    {
        'slug': 'padma-nadir-majhi',
        'title_bn': 'পদ্মানদীর মাঝি',
        'title_banglish': ['padma nadir majhi', 'padmanadir majhi', 'podda nodir majhi', 'padma nodir majhi'],
        'author_bn': 'মানিক বন্দ্যোপাধ্যায়',
        'author_banglish': ['manik bandopadhyay', 'manik bandyopadhyay', 'manik bondopadhyay'],
        'publisher_bn': 'কথাপ্রকাশ',
        'category_slug': 'uponyas',
        'pages': 168, 'year': 1936, 'language_bn': 'বাংলা',
        'mrp': 280, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 4, 'available_copies': 4,
        'cover_palette': 'cover-indigo', 'is_featured': True,
        'summary_bn': 'পদ্মাপাড়ের কেতুপুর গ্রামের জেলে কুবের, কপিলা ও রহস্যময় হোসেন মিয়ার জীবনসংগ্রাম ও ময়নাদ্বীপের স্বপ্নের অনবদ্য সাহিত্যিক দলিল।',
    },
    {
        'slug': 'nondito-noroke',
        'title_bn': 'নন্দিত নরকে',
        'title_banglish': ['nondito noroke', 'nandita narake', 'nondito naroke'],
        'author_bn': 'হুমায়ূন আহমেদ',
        'author_banglish': ['humayun ahmed', 'humayun ahmad', 'humayon ahmed'],
        'publisher_bn': 'অন্যপ্রকাশ',
        'category_slug': 'uponyas',
        'pages': 96, 'year': 1972, 'language_bn': 'বাংলা',
        'mrp': 250, 'sale_discount_percent': 15, 'can_buy_new': True,
        'total_copies': 3, 'available_copies': 3,
        'cover_palette': 'cover-slate', 'is_featured': True,
        'summary_bn': 'মধ্যবিত্ত এক বাঙালি পরিবারের নিঃশব্দ বেদনা, মমতা ও অপ্রত্যাশিত ট্র্যাজেডির গল্প—যে উপন্যাসের মাধ্যমে বাংলা কথাসাহিত্যে হুমায়ূন আহমেদের আবির্ভাব।',
    },
    {
        'slug': 'opekkha',
        'title_bn': 'অপেক্ষা',
        'title_banglish': ['opekkha', 'apekkha', 'opekha', 'apekha'],
        'author_bn': 'হুমায়ূন আহমেদ',
        'author_banglish': ['humayun ahmed', 'humayun ahmad', 'humayon ahmed'],
        'publisher_bn': 'অন্যপ্রকাশ',
        'category_slug': 'uponyas',
        'pages': 216, 'year': 1997, 'language_bn': 'বাংলা',
        'mrp': 340, 'sale_discount_percent': 15, 'can_buy_new': True,
        'total_copies': 2, 'available_copies': 2,
        'cover_palette': 'cover-plum', 'is_featured': False,
        'summary_bn': 'হঠাৎ হারিয়ে যাওয়া হাসানের জন্য সুরাইয়া, ইমন ও সুপ্রভার দীর্ঘ প্রতীক্ষা আর জীবনের অনিবার্য বাঁকবদলের হৃদয়স্পর্শী উপন্যাস।',
    },
    {
        'slug': 'golpoguchho',
        'title_bn': 'গল্পগুচ্ছ',
        'title_banglish': ['golpoguchho', 'galpaguchha', 'golpo guchho', 'golpoguccho'],
        'author_bn': 'রবীন্দ্রনাথ ঠাকুর',
        'author_banglish': ['rabindranath tagore', 'robindronath thakur', 'tagore', 'rabindranath'],
        'publisher_bn': 'বিশ্বসাহিত্য কেন্দ্র',
        'category_slug': 'chotogolpo',
        'pages': 812, 'year': 1900, 'language_bn': 'বাংলা',
        'mrp': 780, 'sale_discount_percent': 25, 'can_buy_new': True,
        'total_copies': 2, 'available_copies': 2,
        'cover_palette': 'cover-ochre', 'is_featured': False,
        'summary_bn': 'পোস্টমাস্টার, কাবুলিওয়ালা, ছুটি, শাস্তি ও স্ত্রীর পত্রসহ রবীন্দ্রনাথ ঠাকুরের কালজয়ী ছোটগল্পসমূহের অখণ্ড সংস্করণ।',
    },
    {
        'slug': 'khowabnama',
        'title_bn': 'খোয়াবনামা',
        'title_banglish': ['khowabnama', 'khoabnama', 'khawabnama', 'khowab nama'],
        'author_bn': 'আখতারুজ্জামান ইলিয়াস',
        'author_banglish': ['akhtaruzzaman elias', 'akhtaruzzaman ilias', 'elias'],
        'publisher_bn': 'মাওলা ব্রাদার্স',
        'category_slug': 'uponyas',
        'pages': 408, 'year': 1996, 'language_bn': 'বাংলা',
        'mrp': 620, 'sale_discount_percent': 18, 'can_buy_new': True,
        'total_copies': 2, 'available_copies': 1,
        'cover_palette': 'cover-charcoal', 'is_featured': False,
        'summary_bn': 'তেভাগা আন্দোলন, দেশভাগ ও উত্তরবঙ্গের কাৎলাহার বিলের লোকস্মৃতি ও স্বপ্নের আখ্যানে নির্মিত অনন্য মহাকাব্যিক উপন্যাস।',
    },
    {
        'slug': 'ekattorer-dinguli',
        'title_bn': 'একাত্তরের দিনগুলি',
        'title_banglish': ['ekattorer dinguli', 'ekattorer din guli', '71 er dinguli', 'ekattor'],
        'author_bn': 'জাহানারা ইমাম',
        'author_banglish': ['jahanara imam', 'jahanara emam'],
        'publisher_bn': 'সন্ধানী প্রকাশনী',
        'category_slug': 'itihas-muktijuddho',
        'pages': 312, 'year': 1986, 'language_bn': 'বাংলা',
        'mrp': 450, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 4, 'available_copies': 3,
        'cover_palette': 'cover-indigo', 'is_featured': True,
        'summary_bn': '1971 সালের মার্চ থেকে ডিসেম্বর—অবরুদ্ধ ঢাকায় মুক্তিযুদ্ধ, গেরিলা প্রতিরোধ ও শহীদ রুমীর স্মৃতিকে ঘিরে রচিত অসামান্য দিনলিপি।',
    },
    {
        'slug': 'osomapto-attojiboni',
        'title_bn': 'অসমাপ্ত আত্মজীবনী',
        'title_banglish': ['osomapto attojiboni', 'asamapta atmajibani', 'unfinished memoirs', 'attojiboni'],
        'author_bn': 'শেখ মুজিবুর রহমান',
        'author_banglish': ['sheikh mujibur rahman', 'sheikh mujib', 'bangabandhu'],
        'publisher_bn': 'ইউপিএল (ইউনিভার্সিটি প্রেস লিমিটেড)',
        'category_slug': 'attojiboni',
        'pages': 329, 'year': 2012, 'language_bn': 'বাংলা',
        'mrp': 500, 'sale_discount_percent': 15, 'can_buy_new': True,
        'total_copies': 2, 'available_copies': 2,
        'cover_palette': 'cover-forest', 'is_featured': False,
        'summary_bn': 'কারাগারের খাতায় লেখা ব্যক্তিগত ও রাজনৈতিক স্মৃতিকথা, যেখানে উঠে এসেছে উপমহাদেশের রাজনীতি, ভাষা আন্দোলন ও বাঙালির স্বাধিকার সংগ্রামের প্রাথমিক পর্ব।',
    },
    {
        'slug': 'aranyak',
        'title_bn': 'আরণ্যক',
        'title_banglish': ['aranyak', 'aronnok', 'aronyok', 'aronyak'],
        'author_bn': 'বিভূতিভূষণ বন্দ্যোপাধ্যায়',
        'author_banglish': ['bibhutibhushan bandyopadhyay', 'bibhutibhushan', 'bibhuti bhushan'],
        'publisher_bn': 'প্রথমা প্রকাশন',
        'category_slug': 'uponyas',
        'pages': 256, 'year': 1939, 'language_bn': 'বাংলা',
        'mrp': 360, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 3, 'available_copies': 3,
        'cover_palette': 'cover-forest', 'is_featured': False,
        'summary_bn': 'লবটুলিয়া ও নাড়া-বইহারের বিস্তীর্ণ অরণ্যপ্রকৃতি, প্রান্তিক মানুষ ও সভ্যতার আগ্রাসনের বেদনা নিয়ে বিভূতিভূষণের গীতিকাব্যিক উপন্যাস।',
    },
    {
        'slug': 'shonkhonil-karagar',
        'title_bn': 'শঙ্খনীল কারাগার',
        'title_banglish': ['shonkhonil karagar', 'shankhanil karagar', 'sonkhonil karagar'],
        'author_bn': 'হুমায়ূন আহমেদ',
        'author_banglish': ['humayun ahmed', 'humayun ahmad'],
        'publisher_bn': 'অন্যপ্রকাশ',
        'category_slug': 'uponyas',
        'pages': 112, 'year': 1973, 'language_bn': 'বাংলা',
        'mrp': 260, 'sale_discount_percent': 15, 'can_buy_new': False,
        'total_copies': 2, 'available_copies': 1,
        'cover_palette': 'cover-slate', 'is_featured': True,
        'summary_bn': 'খোকা, রাবেয়া, রুনু ও মন্টুদের ঘিরে ঢাকার এক মধ্যবিত্ত পরিবারের গভীর ভালোবাসা, অপূর্ণতা ও সংসারের চিরন্তন গল্প।',
    },
    {
        'slug': 'kobi',
        'title_bn': 'কবি',
        'title_banglish': ['kobi', 'kabi', 'kobi tarashankar'],
        'author_bn': 'তারাশঙ্কর বন্দ্যোপাধ্যায়',
        'author_banglish': ['tarashankar bandyopadhyay', 'tarashankar', 'tarasankar'],
        'publisher_bn': 'ঐতিহ্য',
        'category_slug': 'uponyas',
        'pages': 224, 'year': 1942, 'language_bn': 'বাংলা',
        'mrp': 350, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 2, 'available_copies': 2,
        'cover_palette': 'cover-terracotta', 'is_featured': False,
        'summary_bn': 'ডোম বংশে জন্ম নেওয়া কবিয়াল নিতাইচরণের কবিসত্তা, ঠাকুরঝি ও বসনের প্রতি গভীর অনুরাগ আর জীবনের ক্ষণস্থায়িত্বের অসামান্য উপাখ্যান।',
    },
    {
        'slug': 'titas-ekti-nodir-nam',
        'title_bn': 'তিতাস একটি নদীর নাম',
        'title_banglish': ['titas ekti nodir nam', 'titas ekti nadir naam', 'titas', 'titas nodi'],
        'author_bn': 'অদ্বৈত মল্লবর্মণ',
        'author_banglish': ['adwaita mallabarman', 'odwoito mollobormon', 'advaita mallabarman'],
        'publisher_bn': 'কথাপ্রকাশ',
        'category_slug': 'uponyas',
        'pages': 288, 'year': 1956, 'language_bn': 'বাংলা',
        'mrp': 420, 'sale_discount_percent': 18, 'can_buy_new': True,
        'total_copies': 2, 'available_copies': 2,
        'cover_palette': 'cover-ochre', 'is_featured': False,
        'summary_bn': 'তিতাস নদীতীরের মালো সম্প্রদায়ের সংস্কৃতি, গান, উৎসব, জীবিকা ও ধীরে ধীরে শুকিয়ে যাওয়া নদীর সাথে এক জনগোষ্ঠীর ভাঙনের মহাকাব্য।',
    },
    {
        'slug': 'sanjhbatir-rupkothara',
        'title_bn': 'সাঁঝবাতির রূপকথারা',
        'title_banglish': ['sanjhbatir rupkothara', 'sajhbatir rupkothara', 'sanjhbati', 'sajhbati'],
        'author_bn': 'জয় গোস্বামী',
        'author_banglish': ['joy goswami', 'jay goswami', 'joi goswami'],
        'publisher_bn': 'আনন্দ পাবলিশার্স',
        'category_slug': 'kobita',
        'pages': 144, 'year': 1998, 'language_bn': 'বাংলা',
        'mrp': 300, 'sale_discount_percent': 15, 'can_buy_new': False,
        'total_copies': 2, 'available_copies': 2,
        'cover_palette': 'cover-plum', 'is_featured': False,
        'summary_bn': 'অদ্ভুত ছন্দ, কল্পনা ও নাগরিক একাকিত্বের সুরে বোনা জয় গোস্বামীর অন্যতম জনপ্রিয় কাব্যোপন্যাস ও কবিতার সংকলন।',
    },
    {
        'slug': 'bonolota-sen',
        'title_bn': 'বনলতা সেন',
        'title_banglish': ['bonolota sen', 'banalata sen', 'bonolota', 'jibanananda'],
        'author_bn': 'জীবনানন্দ দাশ',
        'author_banglish': ['jibanananda das', 'jibonanondo dash', 'jibanananda dash'],
        'publisher_bn': 'বেঙ্গল পাবলিকেশন্স',
        'category_slug': 'kobita',
        'pages': 96, 'year': 1942, 'language_bn': 'বাংলা',
        'mrp': 220, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 4, 'available_copies': 4,
        'cover_palette': 'cover-parchment', 'is_featured': False,
        'summary_bn': 'হাজার বছর ধরে পথ হাঁটা ক্লান্ত মানুষের দু-দণ্ড শান্তির অনুসন্ধান—আধুনিক বাংলা কবিতার সবচেয়ে স্মরণীয় কাব্যগ্রন্থ।',
    },
    {
        'slug': 'nineteen-eighty-four-bn',
        'title_bn': '1984 (অনুবাদ)',
        'title_banglish': ['1984', 'nineteen eighty four', 'unishsho churashi', 'big brother'],
        'author_bn': 'জর্জ অরওয়েল',
        'author_banglish': ['george orwell', 'orwell', 'jorj orwel'],
        'publisher_bn': 'বাতিঘর',
        'category_slug': 'onubad',
        'pages': 336, 'year': 1949, 'language_bn': 'বাংলা (অনুবাদ)',
        'mrp': 440, 'sale_discount_percent': 22, 'can_buy_new': True,
        'total_copies': 3, 'available_copies': 2,
        'cover_palette': 'cover-charcoal', 'is_featured': True,
        'summary_bn': 'সর্বগ্রাসী নজরদারি, সত্যের বিকৃতি ও ব্যক্তিস্বাধীনতার লড়াই নিয়ে জর্জ অরওয়েলের চিরায়ত ডিস্টোপিয়ান উপন্যাসের প্রাঞ্জল বাংলা অনুবাদ।',
    },
    {
        'slug': 'the-alchemist-bn',
        'title_bn': 'দ্যা অ্যালকেমিস্ট (অনুবাদ)',
        'title_banglish': ['the alchemist', 'alchemist', 'alkemist', 'dya alchemist'],
        'author_bn': 'পাউলো কোয়েলহো',
        'author_banglish': ['paulo coelho', 'paulo koyelho', 'coelho'],
        'publisher_bn': 'সন্দেশ প্রকাশনী',
        'category_slug': 'onubad',
        'pages': 192, 'year': 1988, 'language_bn': 'বাংলা (অনুবাদ)',
        'mrp': 310, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 3, 'available_copies': 3,
        'cover_palette': 'cover-ochre', 'is_featured': False,
        'summary_bn': 'আন্দালুসিয়ার মেষপালক সান্তিয়াগোর স্বপ্নের সন্ধানে মিসরের পিরামিড অভিমুখে যাত্রা এবং আত্ম-অন্বেষণের রূপকথা।',
    },
    {
        'slug': 'sapiens-bn',
        'title_bn': 'সেপিয়েন্স (অনুবাদ)',
        'title_banglish': ['sapiens', 'a brief history of humankind', 'sepiens', 'sapiens bangla'],
        'author_bn': 'ইউভাল নোয়া হারারি',
        'author_banglish': ['yuval noah harari', 'harari', 'yuval harari'],
        'publisher_bn': 'প্রথমা প্রকাশন',
        'category_slug': 'biggan-chinta',
        'pages': 496, 'year': 2011, 'language_bn': 'বাংলা (অনুবাদ)',
        'mrp': 680, 'sale_discount_percent': 25, 'can_buy_new': True,
        'total_copies': 2, 'available_copies': 1,
        'cover_palette': 'cover-indigo', 'is_featured': False,
        'summary_bn': 'প্রস্তর যুগ থেকে আধুনিক সভ্যতা—মানবজাতির বিবর্তন, জ্ঞানবিপ্লব, কৃষি ও বিজ্ঞানের সংক্ষিপ্ত ইতিহাস।',
    },
    {
        'slug': 'cosmos-bn',
        'title_bn': 'কসমস (অনুবাদ)',
        'title_banglish': ['cosmos', 'kosmos', 'carl sagan cosmos'],
        'author_bn': 'কার্ল সাগান',
        'author_banglish': ['carl sagan', 'karl sagan', 'sagan'],
        'publisher_bn': 'আদর্শ',
        'category_slug': 'biggan-chinta',
        'pages': 432, 'year': 1980, 'language_bn': 'বাংলা (অনুবাদ)',
        'mrp': 590, 'sale_discount_percent': 20, 'can_buy_new': True,
        'total_copies': 1, 'available_copies': 0,
        'cover_palette': 'cover-slate', 'is_featured': False,
        'summary_bn': 'মহাবিশ্বের উৎপত্তি, নক্ষত্র, গ্রহ-উপগ্রহ ও মানবসভ্যতার মহাজাগতিক অবস্থান নিয়ে কার্ল সাগানের বিখ্যাত বিজ্ঞানগ্রন্থের বাংলা অনুবাদ।',
    },
]

DONORS_SEED = [
    {
        'name': 'তানভীর আহমেদ চৌধুরী', 'district': 'ঢাকা', 'joined': date(2024, 3, 14),
        'books': [
            ('চিলেকোঠার সেপাই', 'আখতারুজ্জামান ইলিয়াস', 550, 'নতুনের মতো', date(2024, 3, 14), 'cover-terracotta'),
            ('খোয়াবনামা', 'আখতারুজ্জামান ইলিয়াস', 620, 'ভালো', date(2024, 3, 14), 'cover-charcoal'),
            ('যদ্যপি আমার গুরু', 'আহমদ ছফা', 320, 'নতুনের মতো', date(2024, 3, 14), 'cover-forest'),
            ('গাভী বিত্তান্ত', 'আহমদ ছফা', 260, 'ভালো', date(2024, 8, 19), 'cover-slate'),
            ('একাত্তরের দিনগুলি', 'জাহানারা ইমাম', 450, 'নতুনের মতো', date(2024, 8, 19), 'cover-indigo'),
            ('পুতুলনাচের ইতিকথা', 'মানিক বন্দ্যোপাধ্যায়', 380, 'ভালো', date(2024, 8, 19), 'cover-parchment'),
            ('সেপিয়েন্স (অনুবাদ)', 'ইউভাল নোয়া হারারি', 680, 'নতুনের মতো', date(2025, 1, 5), 'cover-indigo'),
            ('আরণ্যক', 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', 360, 'ভালো', date(2025, 1, 5), 'cover-forest'),
            ('তিতাস একটি নদীর নাম', 'অদ্বৈত মল্লবর্মণ', 420, 'ভালো', date(2025, 1, 5), 'cover-ochre'),
        ],
    },
    {
        'name': 'নুসরাত জাহান মিম', 'district': 'চট্টগ্রাম', 'joined': date(2024, 5, 22),
        'books': [
            ('গল্পগুচ্ছ', 'রবীন্দ্রনাথ ঠাকুর', 780, 'নতুনের মতো', date(2024, 5, 22), 'cover-ochre'),
            ('শেষের কবিতা', 'রবীন্দ্রনাথ ঠাকুর', 240, 'ভালো', date(2024, 5, 22), 'cover-parchment'),
            ('বনলতা সেন', 'জীবনানন্দ দাশ', 220, 'নতুনের মতো', date(2024, 5, 22), 'cover-parchment'),
            ('সাঁঝবাতির রূপকথারা', 'জয় গোস্বামী', 300, 'ভালো', date(2024, 11, 11), 'cover-plum'),
            ('অপেক্ষা', 'হুমায়ূন আহমেদ', 340, 'নতুনের মতো', date(2024, 11, 11), 'cover-plum'),
            ('নন্দিত নরকে', 'হুমায়ূন আহমেদ', 250, 'ভালো', date(2024, 11, 11), 'cover-slate'),
            ('কবি', 'তারাশঙ্কর বন্দ্যোপাধ্যায়', 350, 'ভালো', date(2024, 11, 11), 'cover-terracotta'),
            ('দ্যা অ্যালকেমিস্ট (অনুবাদ)', 'পাউলো কোয়েলহো', 310, 'নতুনের মতো', date(2024, 11, 11), 'cover-ochre'),
        ],
    },
    {
        'name': 'মাহমুদুল হাসান সিদ্দিকী', 'district': 'রাজশাহী', 'joined': date(2024, 6, 8),
        'books': [
            ('1984 (অনুবাদ)', 'জর্জ অরওয়েল', 440, 'নতুনের মতো', date(2024, 6, 8), 'cover-charcoal'),
            ('অ্যানিম্যাল ফার্ম (অনুবাদ)', 'জর্জ অরওয়েল', 220, 'ভালো', date(2024, 6, 8), 'cover-slate'),
            ('কসমস (অনুবাদ)', 'কার্ল সাগান', 590, 'নতুনের মতো', date(2024, 6, 8), 'cover-indigo'),
            ('অসমাপ্ত আত্মজীবনী', 'শেখ মুজিবুর রহমান', 500, 'নতুনের মতো', date(2024, 10, 18), 'cover-forest'),
            ('বাঙালির ইতিহাস (আদিপর্ব)', 'নীহাররঞ্জন রায়', 850, 'ভালো', date(2024, 10, 18), 'cover-terracotta'),
            ('পদ্মানদীর মাঝি', 'মানিক বন্দ্যোপাধ্যায়', 280, 'ভালো', date(2024, 10, 18), 'cover-indigo'),
            ('লালসালু', 'সৈয়দ ওয়ালীউল্লাহ', 230, 'পড়ার যোগ্য', date(2024, 10, 18), 'cover-ochre'),
        ],
    },
    {
        'name': 'ফারজানা আক্তার', 'district': 'সিলেট', 'joined': date(2024, 7, 19),
        'books': [
            ('শঙ্খনীল কারাগার', 'হুমায়ূন আহমেদ', 260, 'ভালো', date(2024, 7, 19), 'cover-slate'),
            ('জোছনা ও জননীর গল্প', 'হুমায়ূন আহমেদ', 650, 'নতুনের মতো', date(2024, 7, 19), 'cover-forest'),
            ('পথের পাঁচালী', 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', 380, 'ভালো', date(2024, 7, 19), 'cover-ochre'),
            ('অপরাজিত', 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', 480, 'ভালো', date(2024, 12, 12), 'cover-forest'),
            ('দৃষ্টিপ্রদীপ', 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', 290, 'পড়ার যোগ্য', date(2024, 12, 12), 'cover-parchment'),
            ('আদর্শ হিন্দু হোটেল', 'বিভূতিভূষণ বন্দ্যোপাধ্যায়', 270, 'ভালো', date(2024, 12, 12), 'cover-terracotta'),
        ],
    },
    {
        'name': 'সাদমান সাকিব', 'district': 'ঢাকা', 'joined': date(2024, 9, 3),
        'books': [
            ('যদ্যপি আমার গুরু', 'আহমদ ছফা', 320, 'নতুনের মতো', date(2024, 9, 3), 'cover-forest'),
            ('বাঙালি মুসলমানের মন', 'আহমদ ছফা', 360, 'নতুনের মতো', date(2024, 9, 3), 'cover-charcoal'),
            ('অর্ধেক নারী অর্ধেক ঈশ্বরী', 'আহমদ ছফা', 340, 'ভালো', date(2024, 9, 3), 'cover-plum'),
            ('পুষ্প বৃক্ষ এবং বিহঙ্গ পুরাণ', 'আহমদ ছফা', 240, 'ভালো', date(2024, 9, 3), 'cover-forest'),
            ('ওঙ্কার', 'আহমদ ছফা', 200, 'ভালো', date(2024, 9, 3), 'cover-terracotta'),
            ('চাঁদের অমাবস্যা', 'সৈয়দ ওয়ালীউল্লাহ', 260, 'নতুনের মতো', date(2024, 9, 3), 'cover-indigo'),
        ],
    },
    {
        'name': 'রুবাইয়াত করিম', 'district': 'খুলনা', 'joined': date(2024, 9, 27),
        'books': [
            ('হাজার বছর ধরে', 'জহির রায়হান', 220, 'ভালো', date(2024, 9, 27), 'cover-ochre'),
            ('আরেক ফাল্গুন', 'জহির রায়হান', 200, 'ভালো', date(2024, 9, 27), 'cover-terracotta'),
            ('বরফ গলা নদী', 'জহির রায়হান', 240, 'নতুনের মতো', date(2024, 9, 27), 'cover-indigo'),
            ('একাত্তরের দিনগুলি', 'জাহানারা ইমাম', 450, 'ভালো', date(2024, 9, 27), 'cover-indigo'),
            ('মা', 'আনিসুল হক', 350, 'নতুনের মতো', date(2024, 9, 27), 'cover-charcoal'),
        ],
    },
    {
        'name': 'আশরাফুল ইসলাম', 'district': 'কুমিল্লা', 'joined': date(2024, 10, 15),
        'books': [
            ('সেই সময়', 'সুনীল গঙ্গোপাধ্যায়', 720, 'ভালো', date(2024, 10, 15), 'cover-terracotta'),
            ('প্রথম আলো', 'সুনীল গঙ্গোপাধ্যায়', 780, 'নতুনের মতো', date(2024, 10, 15), 'cover-ochre'),
            ('পূর্ব-পশ্চিম', 'সুনীল গঙ্গোপাধ্যায়', 820, 'ভালো', date(2024, 10, 15), 'cover-slate'),
            ('কাকাবাবু সমগ্র (1ম খণ্ড)', 'সুনীল গঙ্গোপাধ্যায়', 540, 'ভালো', date(2024, 10, 15), 'cover-forest'),
            ('অরণ্যের দিনরাত্রি', 'সুনীল গঙ্গোপাধ্যায়', 260, 'ভালো', date(2024, 10, 15), 'cover-parchment'),
        ],
    },
    {
        'name': 'সুমাইয়া রহমান', 'district': 'বগুড়া', 'joined': date(2024, 11, 4),
        'books': [
            ('সাতকাহন', 'সমরেশ মজুমদার', 680, 'নতুনের মতো', date(2024, 11, 4), 'cover-plum'),
            ('উত্তরাধিকার', 'সমরেশ মজুমদার', 450, 'ভালো', date(2024, 11, 4), 'cover-indigo'),
            ('কালবেলা', 'সমরেশ মজুমদার', 480, 'ভালো', date(2024, 11, 4), 'cover-charcoal'),
            ('কালপুরুষ', 'সমরেশ মজুমদার', 520, 'ভালো', date(2024, 11, 4), 'cover-slate'),
        ],
    },
    {
        'name': 'নাফিস ইকবাল', 'district': 'বরিশাল', 'joined': date(2024, 11, 29),
        'books': [
            ('বনলতা সেন', 'জীবনানন্দ দাশ', 220, 'নতুনের মতো', date(2024, 11, 29), 'cover-parchment'),
            ('রূপসী বাংলা', 'জীবনানন্দ দাশ', 240, 'নতুনের মতো', date(2024, 11, 29), 'cover-forest'),
            ('ধূসর পাণ্ডুলিপি', 'জীবনানন্দ দাশ', 250, 'ভালো', date(2024, 11, 29), 'cover-slate'),
            ('মাল্যবান', 'জীবনানন্দ দাশ', 310, 'ভালো', date(2024, 11, 29), 'cover-ochre'),
        ],
    },
    {
        'name': 'মেহেদী হাসান রনি', 'district': 'ময়মনসিংহ', 'joined': date(2024, 12, 14),
        'books': [
            ('দেশে বিদেশে', 'সৈয়দ মুজতবা আলী', 420, 'নতুনের মতো', date(2024, 12, 14), 'cover-ochre'),
            ('শবনম', 'সৈয়দ মুজতবা আলী', 320, 'ভালো', date(2024, 12, 14), 'cover-plum'),
            ('চাচা কাহিনী', 'সৈয়দ মুজতবা আলী', 300, 'ভালো', date(2024, 12, 14), 'cover-terracotta'),
            ('পঞ্চতন্ত্র', 'সৈয়দ মুজতবা আলী', 350, 'ভালো', date(2024, 12, 14), 'cover-forest'),
        ],
    },
    {
        'name': 'অর্পিতা সেনগুপ্ত', 'district': 'গাজীপুর', 'joined': date(2025, 1, 9),
        'books': [
            ('চোখের বালি', 'রবীন্দ্রনাথ ঠাকুর', 340, 'নতুনের মতো', date(2025, 1, 9), 'cover-parchment'),
            ('গোরা', 'রবীন্দ্রনাথ ঠাকুর', 480, 'ভালো', date(2025, 1, 9), 'cover-indigo'),
            ('ঘরে-বাইরে', 'রবীন্দ্রনাথ ঠাকুর', 320, 'ভালো', date(2025, 1, 9), 'cover-terracotta'),
        ],
    },
    {
        'name': 'ইমরান হোসেন নাবিল', 'district': 'চট্টগ্রাম', 'joined': date(2025, 1, 24),
        'books': [
            ('সোফির জগৎ (অনুবাদ)', 'ইয়স্তাইন গার্ডার', 640, 'নতুনের মতো', date(2025, 1, 24), 'cover-indigo'),
            ('দ্যা অ্যালকেমিস্ট (অনুবাদ)', 'পাউলো কোয়েলহো', 310, 'নতুনের মতো', date(2025, 1, 24), 'cover-ochre'),
            ('কাইট রানার (অনুবাদ)', 'খালেদ হোসেইনি', 420, 'ভালো', date(2025, 1, 24), 'cover-slate'),
        ],
    },
]


class Command(BaseCommand):
    help = 'Seed SPHOTIK database idempotently with categories, 20 books, and demo accounts.'

    def handle(self, *args, **options):
        cat_map = {}
        for order, slug, name_bn, name_en in CATEGORIES_SEED:
            cat, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={'name_bn': name_bn, 'name_en': name_en, 'display_order': order},
            )
            cat_map[slug] = cat

        book_map = {}
        for entry in BOOKS_SEED:
            defaults = {k: v for k, v in entry.items() if k not in ('slug', 'category_slug')}
            defaults['category'] = cat_map[entry['category_slug']]
            book, _ = Book.objects.update_or_create(slug=entry['slug'], defaults=defaults)
            book_map[entry['slug']] = book

        # Demo Admin
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser(
                username='admin',
                email='admin@sphotik.com',
                password='admin1234',
                full_name_bn='স্ফটিক অ্যাডমিন',
                district_bn='ঢাকা',
            )

        # Demo Active Member
        now = timezone.now()
        active_user, created_active = User.objects.get_or_create(
            email='rafiul@sphotik.com',
            defaults={
                'username': 'rafiul@sphotik.com',
                'phone': '01712458920',
                'full_name_bn': 'রাফিউল ইসলাম',
                'district_bn': 'ঢাকা',
                'email_verified': True,
                'email_verified_at': now,
                'membership_status': User.MembershipStatus.ACTIVE,
                'membership_path': User.MembershipPath.DONATE,
                'borrow_limit_bdt': 1500,
                'membership_started_at': now - timedelta(days=340),
                'membership_expires_at': now + timedelta(days=755),
            },
        )
        if created_active:
            active_user.set_password('member1234')
            active_user.save()
            DeliveryAddress.objects.create(
                user=active_user,
                label_bn='বাসা (ধানমন্ডি)',
                division_bn='ঢাকা',
                district_bn='ঢাকা',
                area_bn='ধানমন্ডি',
                address_line_bn='রোড 9/এ, বাড়ি 42, ফ্ল্যাট 3বি, ধানমন্ডি, ঢাকা-1209',
                phone='01712458920',
                is_default=True,
            )
            DeliveryAddress.objects.create(
                user=active_user,
                label_bn='অফিস (কারওয়ান বাজার)',
                division_bn='ঢাকা',
                district_bn='ঢাকা',
                area_bn='তেজগাঁও',
                address_line_bn='5ম তলা, টিসিবি ভবন সংলগ্ন, কারওয়ান বাজার, ঢাকা-1215',
                phone='01712458920',
                is_default=False,
            )
            for slug in ('chilekothar-sepai', 'khowabnama', 'sapiens-bn'):
                if slug in book_map:
                    SavedBook.objects.get_or_create(user=active_user, book=book_map[slug])

        # Demo Pending Member
        pending_user, created_pending = User.objects.get_or_create(
            email='tasnim@sphotik.com',
            defaults={
                'username': 'tasnim@sphotik.com',
                'phone': '01819672310',
                'full_name_bn': 'তাসনিম জাহান',
                'district_bn': 'চট্টগ্রাম',
                'email_verified': True,
                'email_verified_at': now,
                'membership_status': User.MembershipStatus.PENDING,
                'membership_path': User.MembershipPath.FUND,
                'borrow_limit_bdt': 1000,
            },
        )
        if created_pending:
            pending_user.set_password('member1234')
            pending_user.save()
            DeliveryAddress.objects.create(
                user=pending_user,
                label_bn='বাসা',
                division_bn='চট্টগ্রাম',
                district_bn='চট্টগ্রাম',
                area_bn='নাসিরাবাদ',
                address_line_bn='রোড নং 4, হাউস 16, নাসিরাবাদ হাউজিং সোসাইটি',
                phone='01819672310',
                is_default=True,
            )

        # Ensure demo pending user has a pending MembershipApplication
        if not MembershipApplication.objects.filter(user=pending_user).exists():
            MembershipApplication.objects.create(
                user=pending_user,
                path=MembershipApplication.Path.FUND,
                status=MembershipApplication.Status.PENDING,
                full_name_bn=pending_user.full_name_bn,
                phone=pending_user.phone or '01819672310',
                district_bn=pending_user.district_bn,
                fund_amount_bdt=1000,
                payment_method=MembershipApplication.PaymentMethod.BKASH,
                sender_phone='01819672310',
                transaction_id='BKS9K42M8P',
                non_refundable_accepted=True,
            )

        # Seed default PaymentMethods idempotently (admin edits are preserved)
        for idx, pm in enumerate(DEFAULT_PAYMENT_METHODS, start=1):
            PaymentMethod.objects.get_or_create(
                slug=pm['id'],
                defaults={
                    'name_bn': pm['name_bn'],
                    'type_bn': pm['type_bn'],
                    'account_number': pm['account_number'],
                    'account_number_bn': pm['account_number_bn'],
                    'instruction_bn': pm['instruction_bn'],
                    'is_active': True,
                    'display_order': idx,
                },
            )

        # Sample BookRequest
        BookRequest.objects.get_or_create(
            title_bn='দিবারাত্রির কাব্য',
            author_bn='মানিক বন্দ্যোপাধ্যায়',
            defaults={
                'user': active_user,
                'publisher_bn': 'ঐতিহ্য',
                'note_bn': 'অনেক দিন ধরে খুঁজছি, লাইব্রেরিতে যুক্ত হলে খুব উপকার হতো।',
                'status': BookRequest.Status.LISTED,
            },
        )

        # Seed 12 Donors & their Donated Books idempotently
        title_to_book = {b.title_bn: b for b in Book.objects.all()}
        for d_data in DONORS_SEED:
            donor, _ = Donor.objects.get_or_create(
                display_name_bn=d_data['name'],
                district_bn=d_data['district'],
                defaults={
                    'joined_date': d_data['joined'],
                    'books_donated_count': len(d_data['books']),
                    'is_public': True,
                },
            )
            for title_bn, author_bn, mrp, cond, d_date, palette in d_data['books']:
                DonatedBook.objects.get_or_create(
                    donor=donor,
                    title_bn=title_bn,
                    author_bn=author_bn,
                    defaults={
                        'mrp': mrp,
                        'condition_bn': cond,
                        'donated_date': d_date,
                        'cover_palette': palette,
                        'linked_book': title_to_book.get(title_bn),
                    },
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'Seeded {Category.objects.count()} categories, {Book.objects.count()} books, '
                f'{Donor.objects.count()} donors ({DonatedBook.objects.count()} donated books), '
                f'and {User.objects.count()} users successfully.'
            )
        )
