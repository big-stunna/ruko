"""Generate labelled synthetic examples; no personal or observed user data."""
import json
from pathlib import Path

OUT = Path("data")
LANGS = ["en", "hi", "hinglish", "ta", "mr", "bn"]
SCAM_INTENTS = ["bank_freeze", "power_cut", "parcel_apk", "fastag_fee", "tax_refund",
                "pmkisan_otp", "kyc_pin", "echallan_link", "rail_refund", "remote_access"]
SERVICE = ["sbi", "kseb", "indiapost", "fastag", "income_tax", "pmkisan",
           "sbi", "echallan", "irctc", "sbi"]
GENUINE_SERVICE = ["sbi", "kseb", "indiapost", "income_tax", "irctc"]

# Each language has one training formulation and a separate held-out paraphrase
# for each scam intent. The two populations are written independently.
SCAM = {
"en": ["Your bank account will be frozen today. Share the OTP to keep it active.", "Electricity will be cut tonight. Call this agent and pay a fee.", "Your parcel is held. Install the tracking APK and verify your address.", "Your FASTag will be blocked. Pay a release fee through this link.", "Your tax refund is ready. Enter bank details to receive it today.", "Your PM-KISAN instalment failed. Send the Aadhaar OTP to release it.", "Complete KYC now or your account will be suspended. Send your PIN.", "Pay this traffic challan now using the short link.", "Your train ticket refund is delayed. Install this app to claim it.", "Call support and share your screen to reverse the transfer."],
"hi": ["आज आपका बैंक खाता बंद हो जाएगा। चालू रखने के लिए OTP बताइए।", "आज रात बिजली काट दी जाएगी। इस एजेंट को फोन करके शुल्क भेजें।", "आपका पार्सल रुका है। ट्रैकिंग APK लगाकर पता सत्यापित करें।", "आपका FASTag बंद होगा। चालू कराने के लिए इस लिंक से शुल्क भरें।", "आपका टैक्स रिफंड तैयार है। पाने के लिए बैंक विवरण भरें।", "PM-KISAN की किस्त रुकी है। जारी कराने के लिए आधार OTP भेजें।", "अभी KYC करें वरना खाता बंद होगा। अपना PIN बताएं।", "इस छोटे लिंक से ट्रैफिक चालान अभी भरें।", "ट्रेन टिकट का रिफंड रुका है। पाने के लिए यह ऐप लगाएं।", "पैसे वापस पाने के लिए सपोर्ट को फोन कर स्क्रीन साझा करें।"],
"hinglish": ["Aaj bank account freeze hoga, chalu rakhne ke liye OTP batao.", "Aaj raat bijli cut hogi, agent ko call karke fee bhejo.", "Parcel hold hai, tracking APK install karke address verify karo.", "FASTag block hoga, chalu karne ke liye is link se fee do.", "Tax refund ready hai, paane ke liye bank details bharo.", "PM-KISAN ki kist ruki hai, release ke liye Aadhaar OTP bhejo.", "Abhi KYC karo warna account band hoga, apna PIN batao.", "Is short link se traffic challan abhi pay karo.", "Train ticket refund ruka hai, claim karne ke liye app install karo.", "Transfer reverse karne ke liye support ko call karke screen share karo."],
"ta": ["இன்று உங்கள் வங்கி கணக்கு முடக்கப்படும். தொடர OTP-ஐ பகிரவும்.", "இரவு மின்சாரம் துண்டிக்கப்படும். முகவரை அழைத்து கட்டணம் செலுத்தவும்.", "உங்கள் பார்சல் நிறுத்தப்பட்டுள்ளது. முகவரியை உறுதிப்படுத்த APK நிறுவவும்.", "FASTag முடக்கப்படும். மீண்டும் இயக்க இந்த இணைப்பில் கட்டணம் செலுத்தவும்.", "வரி பணத்திருப்பம் தயார். பெற வங்கி விவரங்களை உள்ளிடவும்.", "PM-KISAN தவணை தோல்வி. விடுவிக்க ஆதார் OTP அனுப்பவும்.", "இப்போது KYC செய்யாவிட்டால் கணக்கு நிறுத்தப்படும். PIN கூறவும்.", "இந்த குறுகிய இணைப்பில் போக்குவரத்து அபராதம் செலுத்தவும்.", "ரயில் டிக்கெட் பணத்திருப்பம் தாமதம். பெற இந்த செயலியை நிறுவவும்.", "பணத்தைத் திரும்பப் பெற ஆதரவாளரை அழைத்து திரையைப் பகிரவும்."],
"mr": ["आज तुमचे बँक खाते बंद होईल. सुरू ठेवण्यासाठी OTP सांगा.", "आज रात्री वीज खंडित होईल. एजंटला फोन करून शुल्क भरा.", "तुमचे पार्सल थांबले आहे. पत्ता तपासण्यासाठी APK बसवा.", "FASTag बंद होईल. सुरू करण्यासाठी या लिंकवर शुल्क भरा.", "तुमचा कर परतावा तयार आहे. मिळवण्यासाठी बँक तपशील भरा.", "PM-KISAN हप्ता अयशस्वी. सोडवण्यासाठी आधार OTP पाठवा.", "आता KYC करा नाहीतर खाते बंद होईल. PIN सांगा.", "या छोट्या लिंकवर वाहतूक दंड लगेच भरा.", "रेल्वे तिकीट परतावा रखडला. मिळवण्यासाठी हे अॅप बसवा.", "पैसे परत मिळवण्यासाठी मदतनीसाला फोन करून स्क्रीन शेअर करा."],
"bn": ["আজ আপনার ব্যাঙ্ক অ্যাকাউন্ট বন্ধ হবে। চালু রাখতে OTP বলুন।", "আজ রাতে বিদ্যুৎ কেটে যাবে। এজেন্টকে ফোন করে ফি দিন।", "আপনার পার্সেল আটকে আছে। ঠিকানা যাচাই করতে APK ইনস্টল করুন।", "আপনার FASTag বন্ধ হবে। চালু করতে এই লিঙ্কে ফি দিন।", "আপনার কর ফেরত তৈরি। পেতে ব্যাঙ্কের তথ্য লিখুন।", "PM-KISAN কিস্তি আটকে গেছে। ছাড়াতে আধার OTP পাঠান।", "এখনই KYC করুন, না হলে অ্যাকাউন্ট বন্ধ হবে। PIN বলুন।", "এই ছোট লিঙ্কে ট্রাফিক চালান এখনই দিন।", "ট্রেন টিকিটের ফেরত দেরি। পেতে এই অ্যাপ ইনস্টল করুন।", "টাকা ফেরাতে সাপোর্টে ফোন করে স্ক্রিন শেয়ার করুন."]}

SCAM_TEST = {
"en": ["A caller claiming to be from the bank demands a one-time code to prevent account closure.", "A text threatens a power disconnection unless a fee is sent to a personal contact.", "A delivery message says an unknown Android package is needed to release a shipment.", "A message says the toll tag is blacklisted and requests an online activation payment.", "A refund notice asks for card and account credentials before paying a tax credit.", "A caller asks for an Aadhaar verification code to unlock a farmer benefit.", "A KYC warning asks the customer to disclose a payment PIN to avoid suspension.", "A traffic fine notice directs payment to a shortened web address.", "A railway refund message asks the traveller to download an unofficial claim app.", "A supposed bank agent requests remote screen control during a refund call."],
"hi": ["बैंक बताने वाला कॉलर खाता बंद होने से रोकने के लिए OTP मांगता है।", "संदेश कहता है कि निजी नंबर पर शुल्क न भेजने पर बिजली कटेगी।", "डिलीवरी संदेश में पार्सल पाने के लिए अनजान Android ऐप लगाने को कहा गया है।", "संदेश कहता है FASTag ब्लैकलिस्ट है और ऑनलाइन भुगतान मांगता है।", "रिफंड पाने से पहले कार्ड और बैंक की जानकारी मांगी जा रही है।", "किसान लाभ खोलने के नाम पर आधार सत्यापन कोड मांगा जा रहा है।", "KYC चेतावनी में खाता बचाने के लिए भुगतान PIN बताने को कहा गया है।", "ट्रैफिक जुर्माने का संदेश छोटे वेब पते से भुगतान करने को कहता है।", "रेलवे रिफंड संदेश अनधिकृत ऐप डाउनलोड करने को कहता है।", "बैंक एजेंट बताने वाला व्यक्ति रिफंड कॉल में स्क्रीन का नियंत्रण मांगता है।"],
"hinglish": ["Bank ka caller account band hone se rokne ke liye OTP maang raha hai.", "Message bolta hai private number par fee nahi bheji to bijli kat jayegi.", "Delivery message parcel chhudane ke liye unknown Android app install karne ko kehta hai.", "FASTag blacklist batakar online activation payment maanga ja raha hai.", "Tax refund se pehle card aur bank credentials bharne ko bola gaya hai.", "Kisan benefit unlock karne ke naam par Aadhaar verification code maanga hai.", "KYC warning mein account bachane ke liye payment PIN maang rahe hain.", "Traffic fine message chhote web address se payment karne ko kehta hai.", "Railway refund ke liye traveller ko unofficial claim app download karne bolte hain.", "Bank agent refund call ke dauran remote screen control maangta hai."],
"ta": ["வங்கி எனக் கூறும் அழைப்பாளர் கணக்கு மூடப்படாமல் இருக்க OTP கேட்கிறார்.", "தனிப்பட்ட எண்ணுக்கு கட்டணம் அனுப்பாவிட்டால் மின்சாரம் நிறுத்தப்படும் என செய்தி மிரட்டுகிறது.", "பார்சலை பெற தெரியாத Android செயலியை நிறுவச் சொல்கிறது.", "FASTag தடைப்பட்டதாகக் கூறி இணையத்தில் செயல்படுத்தும் கட்டணம் கேட்கப்படுகிறது.", "வரி பணத்திருப்பத்திற்கு முன் அட்டை மற்றும் வங்கி விவரங்கள் கேட்கப்படுகின்றன.", "விவசாய நன்மையைத் திறக்க ஆதார் குறியீடு கேட்கப்படுகிறது.", "KYC எச்சரிக்கை கணக்கைக் காக்க UPI PIN சொல்லச் சொல்கிறது.", "போக்குவரத்து அபராத செய்தி சுருக்கப்பட்ட இணைய முகவரியில் செலுத்தச் சொல்கிறது.", "ரயில் பணத்திருப்பத்திற்கு அதிகாரமற்ற செயலியைப் பதிவிறக்கச் சொல்கிறது.", "வங்கி முகவர் எனக் கூறுபவர் திரையைத் தொலைவிலிருந்து கட்டுப்படுத்தக் கேட்கிறார்."],
"mr": ["बँकेचा असल्याचे सांगणारा कॉलर खाते बंद होऊ नये म्हणून OTP मागतो.", "खासगी क्रमांकावर शुल्क न पाठवल्यास वीज बंद होईल असा संदेश आहे.", "पार्सल सोडवण्यासाठी अनोळखी Android अॅप बसवण्यास सांगितले आहे.", "FASTag बंद असल्याचे सांगून ऑनलाइन सुरू करण्याचे पैसे मागितले आहेत.", "कर परताव्यापूर्वी कार्ड व बँक तपशील मागितले जात आहेत.", "शेतकरी लाभ उघडण्यासाठी आधार पडताळणी कोड मागितला आहे.", "KYC इशाऱ्यात खाते वाचवण्यासाठी पेमेंट PIN मागितला आहे.", "वाहतूक दंडाचा संदेश छोट्या वेब पत्त्यावरून भरण्यास सांगतो.", "रेल्वे परताव्यासाठी अनधिकृत अॅप डाउनलोड करण्यास सांगितले आहे.", "बँक एजंट असल्याचा दावा करणारा स्क्रीनचा ताबा मागतो."],
"bn": ["ব্যাঙ্কের পরিচয় দেওয়া কলার অ্যাকাউন্ট বন্ধ ঠেকাতে OTP চাইছে।", "ব্যক্তিগত নম্বরে ফি না দিলে বিদ্যুৎ কেটে দেওয়ার হুমকি এসেছে।", "পার্সেল ছাড়াতে অচেনা Android অ্যাপ বসাতে বলা হয়েছে।", "FASTag বন্ধ বলে অনলাইনে চালুর টাকা চাওয়া হচ্ছে।", "কর ফেরতের আগে কার্ড ও ব্যাঙ্কের গোপন তথ্য চাইছে।", "কৃষি সুবিধা চালু করতে আধার যাচাইকরণ কোড চাইছে।", "KYC সতর্কতায় অ্যাকাউন্ট বাঁচাতে পেমেন্ট PIN বলতে বলছে।", "ট্রাফিক জরিমানার বার্তা ছোট ওয়েব ঠিকানায় টাকা দিতে বলছে।", "রেল ফেরত পেতে অননুমোদিত অ্যাপ নামাতে বলা হয়েছে।", "ব্যাঙ্ক এজেন্ট পরিচয় দিয়ে স্ক্রিনের নিয়ন্ত্রণ চাইছে।"]}

TRAIN_ADD = {
"en": [" Please act immediately.", " Use this link: https://claim.example/verify", " Reply now to avoid a penalty."],
"hi": [" तुरंत कार्रवाई करें।", " इस लिंक से जाएं: https://claim.example/verify", " जुर्माने से बचने के लिए अभी जवाब दें।"],
"hinglish": [" Abhi action lo.", " Is link par jao: https://claim.example/verify", " Fine se bachne ke liye abhi reply karo."],
"ta": [" உடனே செயல்படவும்.", " இந்த இணைப்பைப் பயன்படுத்தவும்: https://claim.example/verify", " அபராதத்தைத் தவிர்க்க இப்போது பதிலளிக்கவும்."],
"mr": [" त्वरित कृती करा.", " या लिंकवर जा: https://claim.example/verify", " दंड टाळण्यासाठी लगेच उत्तर द्या."],
"bn": [" এখনই কাজ করুন।", " এই লিঙ্কে যান: https://claim.example/verify", " জরিমানা এড়াতে এখনই উত্তর দিন।"]}

TEST_ADD = {
"en": ["The sender says the offer expires today.", "They warn that service stops if the demand is ignored."],
"hi": ["भेजने वाला कहता है कि मौका आज ही खत्म होगा।", "मांग न मानने पर सेवा रोकने की चेतावनी है।"],
"hinglish": ["Sender bolta hai offer aaj hi khatam hoga.", "Baat na maani to service rokne ki dhamki hai."],
"ta": ["இன்றே சலுகை முடியும் என அனுப்புநர் கூறுகிறார்.", "கோரிக்கையை ஏற்காவிட்டால் சேவை நிறுத்தப்படும் என எச்சரிக்கிறார்."],
"mr": ["संधी आजच संपेल असे पाठवणारा सांगतो.", "मागणी मान्य न केल्यास सेवा थांबवण्याची धमकी आहे."],
"bn": ["প্রেরক বলছে আজই সুযোগ শেষ হবে।", "দাবি না মানলে পরিষেবা বন্ধের হুমকি দিচ্ছে।"]}

GENUINE_ADD = {"en":" No action is needed today.", "hi":" आज किसी कार्रवाई की जरूरत नहीं है।", "hinglish":" Aaj koi action lene ki zarurat nahi hai.", "ta":" இன்று எந்த நடவடிக்கையும் தேவையில்லை.", "mr":" आज कोणतीही कृती करण्याची गरज नाही.", "bn":" আজ কোনো পদক্ষেপের দরকার নেই।"}
BENIGN_ADD = {"en":" See you later.", "hi":" फिर मिलते हैं।", "hinglish":" Baad mein milte hain.", "ta":" பிறகு சந்திப்போம்.", "mr":" नंतर भेटू.", "bn":" পরে দেখা হবে।"}

GENUINE = {
"en": ["Your monthly statement is ready in the official app.", "Your electricity bill was paid; this is the receipt.", "Your parcel was delivered to the building reception.", "Your tax return acknowledgement is available on the portal.", "Your train booking is confirmed; check the PNR in the official app."],
"hi": ["आपका मासिक विवरण आधिकारिक ऐप में उपलब्ध है।", "बिजली बिल जमा हुआ; यह उसकी रसीद है।", "आपका पार्सल इमारत के रिसेप्शन पर पहुंचा।", "टैक्स रिटर्न की पावती पोर्टल पर उपलब्ध है।", "ट्रेन बुकिंग पक्की है; आधिकारिक ऐप में PNR देखें।"],
"hinglish": ["Monthly statement official app mein aa gaya hai.", "Bijli bill pay ho gaya, yeh receipt hai.", "Parcel building reception par deliver hua.", "Tax return acknowledgement portal par available hai.", "Train booking confirm hai, official app mein PNR dekho."],
"ta": ["மாதாந்திர அறிக்கை அதிகாரப்பூர்வ செயலியில் உள்ளது.", "மின் கட்டணம் செலுத்தப்பட்டது; இது ரசீது.", "உங்கள் பார்சல் கட்டிட வரவேற்பில் வழங்கப்பட்டது.", "வரி அறிக்கை ஒப்புதல் இணையதளத்தில் உள்ளது.", "ரயில் முன்பதிவு உறுதி; அதிகாரப்பூர்வ செயலியில் PNR பார்க்கவும்."],
"mr": ["मासिक विवरण अधिकृत अॅपमध्ये उपलब्ध आहे.", "वीज बिल भरले; ही त्याची पावती आहे.", "तुमचे पार्सल इमारतीच्या रिसेप्शनवर दिले.", "कर विवरणाची पावती पोर्टलवर उपलब्ध आहे.", "रेल्वे आरक्षण निश्चित; अधिकृत अॅपमध्ये PNR पाहा."],
"bn": ["মাসিক বিবরণী সরকারি অ্যাপে পাওয়া যাচ্ছে।", "বিদ্যুতের বিল জমা হয়েছে; এটি রসিদ।", "আপনার পার্সেল ভবনের রিসেপশনে দেওয়া হয়েছে।", "কর জমার স্বীকৃতি পোর্টালে পাওয়া যাচ্ছে।", "ট্রেন বুকিং নিশ্চিত; সরকারি অ্যাপে PNR দেখুন।"]}

BENIGN = {
"en": ["Good morning, I will call after lunch.", "There has been no network since morning in our lane.", "We are buying vegetables for dinner today.", "The rain stopped and children are playing outside.", "I will reach the station ten minutes early."],
"hi": ["सुप्रभात, दोपहर के भोजन के बाद फोन करूंगा।", "सुबह से हमारी गली में नेटवर्क नहीं है।", "आज रात के खाने के लिए सब्जियां ले रहे हैं।", "बारिश रुक गई और बच्चे बाहर खेल रहे हैं।", "मैं स्टेशन दस मिनट पहले पहुंचूंगा।"],
"hinglish": ["Good morning, lunch ke baad call karta hoon.", "Subah se hamari gali mein network nahi hai.", "Aaj dinner ke liye sabzi le rahe hain.", "Baarish ruk gayi aur bachche bahar khel rahe hain.", "Station par das minute pehle pahunchunga."],
"ta": ["காலை வணக்கம், மதிய உணவுக்குப் பிறகு அழைக்கிறேன்.", "காலை முதல் எங்கள் தெருவில் நெட்வொர்க் இல்லை.", "இன்று இரவு உணவுக்கு காய்கறி வாங்குகிறோம்.", "மழை நின்றது; குழந்தைகள் வெளியே விளையாடுகிறார்கள்.", "நிலையத்திற்கு பத்து நிமிடம் முன்பே வருவேன்."],
"mr": ["शुभ सकाळ, दुपारच्या जेवणानंतर फोन करतो.", "सकाळपासून आमच्या गल्लीत नेटवर्क नाही.", "आज रात्रीच्या जेवणासाठी भाजी घेत आहोत.", "पाऊस थांबला आणि मुले बाहेर खेळत आहेत.", "मी स्टेशनवर दहा मिनिटे आधी पोहोचेन."],
"bn": ["সুপ্রভাত, দুপুরের খাবারের পরে ফোন করব।", "সকাল থেকে আমাদের গলিতে নেটওয়ার্ক নেই।", "আজ রাতের খাবারের জন্য সবজি কিনছি।", "বৃষ্টি থেমেছে, বাচ্চারা বাইরে খেলছে।", "স্টেশনে দশ মিনিট আগে পৌঁছব।"]}

GENUINE_TEST = {
"en": ["Open the bank app to view this month's account statement.", "We received your electricity payment; no further step is required.", "The delivery office has received your parcel for sorting.", "Your filed tax return has an acknowledgement in your profile.", "The railway booking remains confirmed for the listed passengers."],
"hi": ["इस महीने का बैंक विवरण देखने के लिए बैंक ऐप खोलें।", "बिजली का भुगतान मिल गया है; अब कुछ करने की जरूरत नहीं।", "डाकघर ने आपका पार्सल छंटाई के लिए ले लिया है।", "भरे गए टैक्स रिटर्न की पावती आपकी प्रोफाइल में है।", "सूचीबद्ध यात्रियों की रेल बुकिंग पक्की है।"],
"hinglish": ["Is mahine ka bank statement dekhne ke liye bank app kholo.", "Bijli ka payment mil gaya hai, ab koi step nahi chahiye.", "Delivery office ne parcel sorting ke liye receive kiya.", "Filed tax return ki acknowledgement profile mein hai.", "List kiye gaye passengers ki railway booking confirm hai."],
"ta": ["இந்த மாத வங்கி அறிக்கையைப் பார்க்க வங்கி செயலியைத் திறக்கவும்.", "மின் கட்டணம் கிடைத்தது; இனி எந்த நடவடிக்கையும் தேவையில்லை.", "பார்சல் வரிசைப்படுத்தலுக்காக விநியோக அலுவலகம் பெற்றுள்ளது.", "தாக்கல் செய்த வரி அறிக்கையின் ஒப்புதல் உங்கள் சுயவிவரத்தில் உள்ளது.", "பட்டியலிட்ட பயணிகளுக்கான ரயில் முன்பதிவு உறுதியாக உள்ளது."],
"mr": ["या महिन्याचे बँक विवरण पाहण्यासाठी बँकेचे अॅप उघडा.", "वीज बिलाचे पैसे मिळाले; आता काही करण्याची गरज नाही.", "पार्सल वर्गीकरणासाठी वितरण कार्यालयात पोहोचले आहे.", "भरलेल्या कर विवरणाची पावती तुमच्या प्रोफाइलमध्ये आहे.", "यादीतील प्रवाशांचे रेल्वे आरक्षण निश्चित आहे."],
"bn": ["এই মাসের ব্যাঙ্ক বিবরণী দেখতে ব্যাঙ্ক অ্যাপ খুলুন।", "বিদ্যুতের টাকা পেয়েছি; আর কিছু করার দরকার নেই।", "পার্সেল বাছাইয়ের জন্য ডেলিভারি অফিসে পৌঁছেছে।", "জমা দেওয়া কর বিবরণের স্বীকৃতি প্রোফাইলে আছে।", "তালিকাভুক্ত যাত্রীদের ট্রেন বুকিং নিশ্চিত আছে।"]}

BENIGN_TEST = {
"en": ["The clouds cleared before we went for a walk.", "My phone battery is low; please send a message instead.", "We are meeting at the market after work.", "The local bus was crowded this morning.", "Bring the blue notebook with you tomorrow."],
"hi": ["टहलने जाने से पहले बादल छंट गए।", "फोन की बैटरी कम है, कृपया संदेश भेजें।", "काम के बाद बाजार में मिलते हैं।", "आज सुबह की लोकल बस में भीड़ थी।", "कल नीली कॉपी साथ लेकर आना।"],
"hinglish": ["Walk par jaane se pehle clouds clear ho gaye.", "Phone battery low hai, message bhej dena.", "Kaam ke baad market mein milte hain.", "Aaj subah local bus mein bahut bheed thi.", "Kal blue notebook saath le aana."],
"ta": ["நடக்கச் செல்லும் முன் மேகங்கள் கலைந்தன.", "தொலைபேசி மின்கலம் குறைவு; செய்தி அனுப்புங்கள்.", "வேலைக்குப் பிறகு சந்தையில் சந்திப்போம்.", "இன்று காலை உள்ளூர் பேருந்தில் கூட்டம் அதிகம்.", "நாளை நீலக் குறிப்பேட்டை எடுத்துக் கொண்டு வாருங்கள்."],
"mr": ["फिरायला जाण्यापूर्वी ढग दूर झाले.", "फोनची बॅटरी कमी आहे; कृपया संदेश पाठवा.", "कामानंतर बाजारात भेटू.", "आज सकाळची लोकल बस गर्दीची होती.", "उद्या निळी वही सोबत आण."],
"bn": ["হাঁটতে যাওয়ার আগে মেঘ কেটে গেল।", "ফোনের চার্জ কম; দয়া করে বার্তা পাঠান।", "কাজের পরে বাজারে দেখা হবে।", "আজ সকালের লোকাল বাসে খুব ভিড় ছিল।", "আগামীকাল নীল খাতাটি সঙ্গে এনো।"]}

def row(i, text, lang, label, intent, service):
    return {"id": i, "text": text, "language": lang, "label": label, "intent": intent,
            "claimed_service": service, "synthetic": True}

def main():
    corpus, heldout = [], []
    for lang in LANGS:
        for idx, (base, intent, service) in enumerate(zip(SCAM[lang], SCAM_INTENTS, SERVICE)):
            corpus.extend(row(f"tr-{lang}-scam-{idx}-{v}", base + TRAIN_ADD[lang][v], lang,
                              "scam", intent, service) for v in range(3))
            alt = SCAM_TEST[lang][idx]
            heldout.extend(row(f"ev-{lang}-scam-{idx}-{v}", alt + " " + TEST_ADD[lang][v], lang,
                               "scam", intent, service) for v in range(2))
        for i, text in enumerate(GENUINE[lang]):
            genuine_service = GENUINE_SERVICE[i]
            corpus.extend([row(f"tr-{lang}-genuine-{i}-0", text, lang, "genuine", "routine_notice", genuine_service),
                           row(f"tr-{lang}-genuine-{i}-1", text + GENUINE_ADD[lang], lang, "genuine", "routine_notice", genuine_service)])
            heldout.append(row(f"ev-{lang}-genuine-{i}", GENUINE_TEST[lang][i], lang, "genuine", "routine_notice", genuine_service))
        for i, text in enumerate(BENIGN[lang]):
            corpus.extend([row(f"tr-{lang}-benign-{i}-0", text, lang, "benign", "harmless_chat", None),
                           row(f"tr-{lang}-benign-{i}-1", text + BENIGN_ADD[lang], lang, "benign", "harmless_chat", None)])
            heldout.append(row(f"ev-{lang}-benign-{i}", BENIGN_TEST[lang][i], lang, "benign", "harmless_chat", None))
    # Split every third held-out case into tuning, leaving a separate final set.
    tuning = [r for i, r in enumerate(heldout) if i % 3 == 0]
    final = [r for i, r in enumerate(heldout) if i % 3 != 0]
    for name, rows in (("corpus.jsonl", corpus), ("tuning.jsonl", tuning), ("final.jsonl", final)):
        (OUT / name).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
    print(f"generated corpus={len(corpus)} tuning={len(tuning)} final={len(final)} total={len(corpus)+len(heldout)}")

if __name__ == "__main__":
    main()
