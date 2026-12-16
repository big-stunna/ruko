"""Madad: post-incident help and guided next steps backed by Param 2 similarity."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from embedding_client import Param2Client
from jaanch_engine import cosine

ROOT = Path(__file__).parent
DATA = ROOT / "data"
INCIDENTS: list[dict[str, Any]] = json.loads((DATA / "incidents.json").read_text())
INCIDENTS_BY_ID: dict[str, dict[str, Any]] = {row["id"]: row for row in INCIDENTS}
VECTORS_PATH = DATA / "incident_vectors.json"

SUPPORTED_LANGUAGES = ("en", "hi", "ta", "hinglish")

# Representative descriptions used to embed each incident type.
INCIDENT_PROMPTS: dict[str, str] = {
    "otp_shared": "I shared my OTP or PIN with a caller or on a link",
    "money_sent": "I sent money or transferred funds via UPI to a scammer",
    "unauthorized_debit": "Money was debited from my bank account or card without my permission",
    "apk_installed": "I downloaded and installed an unknown APK app sent on WhatsApp or SMS",
    "remote_access": "I installed a screen sharing or remote access app like AnyDesk or TeamViewer",
    "sim_suspension": "My SIM card suddenly stopped working or was swapped and I lost mobile network",
    "account_takeover": "Someone hacked my email, WhatsApp, or social media account",
    "phishing_link": "I clicked a suspicious link and opened a fake page",
    "upi_collect": "I received an unexpected UPI collect request or autopay mandate",
    "identity_misuse": "Someone is misusing my Aadhaar or PAN card details",
}

MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "matched": "Here are the immediate steps for this situation.",
        "clarify": "Your situation could match more than one issue. Please pick the closest option below.",
        "uncertain": "We could not match this to a specific incident. Please pick an option below or call 1930 if money is at risk.",
        "follow_up": "Which of these best describes what happened?",
        "what_next": "What may happen next: scammers may try to contact you again posing as bank or police officials, or attempt another transfer. Use only official channels.",
        "warn_family": "Alert: Please be careful of scam messages or calls asking for OTPs, UPI PINs, or APK installs. Verify via official apps/websites and report fraud at 1930 or cybercrime.gov.in.",
    },
    "hi": {
        "matched": "इस स्थिति के लिए तुरंत करने योग्य कदम नीचे दिए गए हैं।",
        "clarify": "आपकी स्थिति एक से अधिक मामलों से मिलती-जुलती है। कृपया नीचे से सबसे सही विकल्प चुनें।",
        "uncertain": "हम इसे किसी एक घटना से निश्चित रूप से नहीं जोड़ सके। कृपया नीचे से विकल्प चुनें या पैसे के जोखिम पर 1930 पर कॉल करें।",
        "follow_up": "इनमें से कौन-सा विकल्प आपकी स्थिति को सबसे बेहतर बताता है?",
        "what_next": "आगे क्या हो सकता है: ठग दोबारा बैंक या पुलिस अधिकारी बनकर संपर्क कर सकते हैं या फिर से पैसे निकालने की कोशिश कर सकते हैं। केवल आधिकारिक माध्यम का उपयोग करें।",
        "warn_family": "चेतावनी: कृपया OTP, UPI PIN या APK इंस्टॉल करने वाले संदिग्ध संदेशों और कॉल से सावधान रहें। आधिकारिक ऐप/वेबसाइट से जांचें और धोखाधड़ी की रिपोर्ट 1930 या cybercrime.gov.in पर करें।",
    },
    "ta": {
        "matched": "இந்த நிலைமைக்கான உடனடி நடவடிக்கைகள் கீழே உள்ளன.",
        "clarify": "உங்கள் நிலைமை ஒன்றுக்கு மேற்பட்ட சிக்கல்களுடன் பொருந்துகிறது. கீழே உள்ள சரியான விருப்பத்தைத் தேர்ந்தெடுக்கவும்.",
        "uncertain": "இதை ஒரு குறிப்பிட்ட சம்பவத்துடன் உறுதிப்படுத்த முடியவில்லை. கீழே உள்ள விருப்பத்தைத் தேர்ந்தெடுக்கவும் அல்லது பணம் ஆபத்தில் இருந்தால் 1930 ஐ அழைக்கவும்.",
        "follow_up": "நடந்ததை எது சிறப்பாக விவரிக்கிறது?",
        "what_next": "அடுத்து என்ன நடக்கலாம்: மோசடியாளர்கள் வங்கி அல்லது காவல்துறை அதிகாரிகள் போல மீண்டும் தொடர்பு கொள்ளலாம் அல்லது பணம் எடுக்க முயற்சிக்கலாம். அதிகாரப்பூர்வ வழிகளை மட்டும் பயன்படுத்தவும்.",
        "warn_family": "எச்சரிக்கை: OTP, UPI PIN அல்லது APK நிறுவச் சொல்லும் சந்தேகத்திற்கிடமான செய்திகள் மற்றும் அழைப்புகளில் கவனமாக இருங்கள். அதிகாரப்பூர்வ வழிகளில் சரிபார்த்து 1930 அல்லது cybercrime.gov.in இல் புகாரளிக்கவும்.",
    },
    "hinglish": {
        "matched": "Is situation ke liye turant karne wale steps neeche diye gaye hain.",
        "clarify": "Aapki situation ek se zyada issues se match karti hai. Please neeche se sabse sahi option chunein.",
        "uncertain": "Hum isse kisi ek incident se pakka match nahi kar paaye. Please neeche se option chunein ya paise ka risk ho to 1930 par call karein.",
        "follow_up": "Inmein se kaunsa option aapki situation ko sabse sahi batata hai?",
        "what_next": "Aage kya ho sakta hai: scammers dubara bank ya police officer bankar call kar sakte hain ya phir se transfer ki koshish kar sakte hain. Sirf official channels use karein.",
        "warn_family": "Alert: Please OTP, UPI PIN ya APK install karne wale scam messages aur calls se savdhan rahein. Official app/website se verify karein aur fraud ki report 1930 ya cybercrime.gov.in par karein.",
    },
}

LOCALIZED_INCIDENTS: dict[str, dict[str, dict[str, Any]]] = {
    "hi": {
        "otp_shared": {
            "name": "OTP या PIN साझा हो गया",
            "steps": [
                "बैंक या सेवा प्रदाता के आधिकारिक ऐप या वेबसाइट से तुरंत संपर्क करें और जानकारी साझा होने की सूचना दें।",
                "यदि पैसे कटे हैं या धोखाधड़ी हो रही है, तो तुरंत 1930 पर कॉल करें और cybercrime.gov.in पर शिकायत दर्ज करें।",
                "शिकायत की रसीद (acknowledgement) और लेन-देन के सबूत सुरक्षित रखें।",
            ],
        },
        "money_sent": {
            "name": "संदिग्ध ठग को पैसे भेजे गए",
            "steps": [
                "तुरंत अपने बैंक या पेमेंट ऐप से संपर्क करें और लेन-देन की रिपोर्ट करें।",
                "तुरंत 1930 पर कॉल करें और तय समय के भीतर पोर्टल पर शिकायत पूरी करें।",
                "लेन-देन आईडी, समय और शिकायत रसीद सुरक्षित रखें।",
            ],
        },
        "unauthorized_debit": {
            "name": "बिना अनुमति बैंक या कार्ड से पैसे कटे",
            "steps": [
                "तुरंत बैंक के आधिकारिक माध्यम से सूचना दें और रसीद नंबर मांगें।",
                "बैंक से प्रभावित कार्ड या भुगतान माध्यम को तुरंत ब्लॉक करने को कहें।",
                "वित्तीय साइबर धोखाधड़ी की रिपोर्ट 1930 और cybercrime.gov.in पर करें।",
            ],
        },
        "apk_installed": {
            "name": "संदिग्ध APK ऐप इंस्टॉल हो गया",
            "steps": [
                "मोबाइल डेटा और Wi-Fi तुरंत बंद करें।",
                "उस ऐप को न खोलें और न ही कोई पासवर्ड/पिन डालें; यदि बैंक एक्सेस का जोखिम हो तो किसी दूसरे सुरक्षित फोन से बैंक को सूचित करें।",
                "1930 / cybercrime.gov.in पर रिपोर्ट करें और CERT-In के नागरिक दिशानिर्देशों का पालन करें।",
            ],
        },
        "remote_access": {
            "name": "स्क्रीन-शेयरिंग या रिमोट-एक्सेस ऐप इंस्टॉल हो गया",
            "steps": [
                "चल रहे रिमोट सेशन को रोकने के लिए मोबाइल डेटा और Wi-Fi तुरंत बंद करें।",
                "किसी दूसरे सुरक्षित डिवाइस से अपने बैंक से संपर्क करें और संभावित एक्सेस की जानकारी दें।",
                "यदि आर्थिक नुकसान हुआ है, तो 1930 पर कॉल करें और साइबर क्राइम पोर्टल पर रिपोर्ट दर्ज करें।",
            ],
        },
        "sim_suspension": {
            "name": "संदिग्ध SIM स्वैप या अचानक नेटवर्क बंद होना",
            "steps": [
                "दूसरे फोन या आधिकारिक वेबसाइट से मोबाइल ऑपरेटर से संपर्क करें और नेटवर्क बंद होने की रिपोर्ट करें।",
                "बैंक के आधिकारिक माध्यम से संपर्क कर खातों और पेमेंट एक्सेस को सुरक्षित करें।",
                "यदि कोई अनधिकृत लेन-देन हुआ है, तो तुरंत बैंक और 1930 को सूचित करें।",
            ],
        },
        "account_takeover": {
            "name": "ईमेल या सोशल मीडिया अकाउंट हैक",
            "steps": [
                "किसी सुरक्षित डिवाइस से सेवा के आधिकारिक रिकवरी पेज का उपयोग करें और पासवर्ड बदलें।",
                "यदि इससे जुड़े वित्तीय खाते को जोखिम है, तो बैंक के आधिकारिक माध्यम से उसे सुरक्षित करें।",
                "लागू होने पर 1930 / cybercrime.gov.in पर वित्तीय साइबर धोखाधड़ी की रिपोर्ट करें।",
            ],
        },
        "phishing_link": {
            "name": "संदिग्ध लिंक खोला, जानकारी नहीं दी",
            "steps": [
                "पेज तुरंत बंद करें; उस पर कोई जानकारी न डालें और न ही कुछ इंस्टॉल करें।",
                "यदि कोई जानकारी दर्ज की है, तो संबंधित सेवा के आधिकारिक माध्यम से संपर्क कर सुरक्षित डिवाइस से पासवर्ड बदलें।",
                "संदिग्ध साइबर गतिविधि की रिपोर्ट cybercrime.gov.in पर करें।",
            ],
        },
        "upi_collect": {
            "name": "अनचाहा UPI कलेक्ट अनुरोध या मैंडेट",
            "steps": [
                "अनुरोध को अस्वीकार (Decline) करें; पैसे प्राप्त करने के लिए कभी UPI PIN न डालें।",
                "आधिकारिक UPI ऐप में अनुरोध की जांच करें और जरूरत पड़ने पर बैंक/ऐप में शिकायत करें।",
                "यदि अनधिकृत पैसा कटा है, तो तुरंत बैंक को सूचित करें और 1930 पर कॉल करें।",
            ],
        },
        "identity_misuse": {
            "name": "आधार या पैन के दुरुपयोग की आशंका",
            "steps": [
                "जारीकर्ता की आधिकारिक वेबसाइट पर जाकर इतिहास जांचें और लागू होने पर सेवा को लॉक या रिपोर्ट करें।",
                "आधिकारिक UIDAI/PAN सहायता केंद्र से संपर्क करें; किसी कॉलर को OTP न बताएं।",
                "यदि पैसे या खाते पर असर पड़ा है, तो बैंक से संपर्क करें और 1930 पर रिपोर्ट करें।",
            ],
        },
    },
    "ta": {
        "otp_shared": {
            "name": "OTP அல்லது PIN பகிரப்பட்டது",
            "steps": [
                "வங்கி அல்லது சேவை வழங்குநரின் அதிகாரப்பூர்வ செயலி அல்லது இணையதளம் மூலம் உடனே தொடர்பு கொண்டு தெரிவிக்கவும்.",
                "பணம் இழந்திருந்தால் அல்லது மோசடி நடந்தால் உடனே 1930 ஐ அழைத்து cybercrime.gov.in இல் புகாரளிக்கவும்.",
                "புகார் ஒப்புகை எண் மற்றும் பரிவர்த்தனை ஆதாரங்களைச் சேமிக்கவும்.",
            ],
        },
        "money_sent": {
            "name": "சந்தேகத்திற்கிடமான நபருக்கு பணம் அனுப்பப்பட்டது",
            "steps": [
                "உடனடியாக உங்கள் வங்கி அல்லது கட்டண செயலியைத் தொடர்பு கொண்டு பரிவர்த்தனையைப் புகாரளிக்கவும்.",
                "உடனே 1930 ஐ அழைக்கவும்; குறிப்பிட்ட நேரத்திற்குள் இணையதளத்தில் புகாரை முடிக்கவும்.",
                "பரிவர்த்தனை எண், நேரம் மற்றும் ஒப்புகை எண்ணை வைத்திருக்கவும்.",
            ],
        },
        "unauthorized_debit": {
            "name": "அனுமதியின்றி வங்கி அல்லது கார்டில் பணம் எடுப்பு",
            "steps": [
                "அதிகாரப்பூர்வ வழி மூலம் உடனே வங்கிக்குத் தெரிவித்து ஒப்புகை எண்ணைப் பெறவும்.",
                "பாதிக்கப்பட்ட கார்டு அல்லது கட்டண வழிகளை உடனே முடக்குமாறு வங்கியிடம் கேட்கவும்.",
                "நிதி சைபர் மோசடியை 1930 மற்றும் cybercrime.gov.in இல் புகாரளிக்கவும்.",
            ],
        },
        "apk_installed": {
            "name": "சந்தேகத்திற்குரிய APK செயலி நிறுவப்பட்டது",
            "steps": [
                "மொபைல் டேட்டா மற்றும் Wi-Fi ஐ உடனே அணைக்கவும்.",
                "அந்த செயலியைத் திறக்கவோ கடவுச்சொல் உள்ளிடவோ வேண்டாம்; வங்கி அணுகல் பாதிக்கப்பட்டிருக்கலாம் எனில் பாதுகாப்பான வேறொரு சாதனத்தில் வங்கியைத் தொடர்பு கொள்ளவும்.",
                "1930 / cybercrime.gov.in இல் புகாரளித்து CERT-In வழிகாட்டுதலைப் பின்பற்றவும்.",
            ],
        },
        "remote_access": {
            "name": "திரைப் பகிர்வு அல்லது ரிமோட் செயலி நிறுவப்பட்டது",
            "steps": [
                "நடைபெறும் ரிமோட் இணைப்பை நிறுத்த மொபைல் டேட்டா மற்றும் Wi-Fi ஐ அணைக்கவும்.",
                "வேறொரு பாதுகாப்பான சாதனத்திலிருந்து வங்கியைத் தொடர்பு கொண்டு கணக்கு அணுகல் குறித்துத் தெரிவிக்கவும்.",
                "பண இழப்பு ஏற்பட்டிருந்தால் 1930 ஐ அழைத்து சைபர் கிரைம் தளத்தில் புகாரளிக்கவும்.",
            ],
        },
        "sim_suspension": {
            "name": "SIM மாற்றம் அல்லது திடீர் நெட்வொர்க் துண்டிப்பு",
            "steps": [
                "அதிகாரப்பூர்வ இணையதளம் அல்லது வேறொரு தொலைபேசி மூலம் மொபைல் நிறுவனத்தைத் தொடர்பு கொண்டு புகாரளிக்கவும்.",
                "வங்கியின் அதிகாரப்பூர்வ வழி மூலம் தொடர்பு கொண்டு கணக்கு மற்றும் கட்டண அணுகலைப் பாதுகாக்கவும்.",
                "அனுமதியற்ற பரிவர்த்தனை நடந்திருந்தால் உடனே வங்கி மற்றும் 1930 க்குத் தெரிவிக்கவும்.",
            ],
        },
        "account_takeover": {
            "name": "மின்னஞ்சல் அல்லது சமூக ஊடகக் கணக்கு ஹேக்",
            "steps": [
                "பாதுகாப்பான சாதனத்திலிருந்து சேவையின் அதிகாரப்பூர்வ மீட்புப் பக்கத்தைப் பயன்படுத்தி கடவுச்சொல்லை மாற்றவும்.",
                "இணைக்கப்பட்ட நிதிக் கணக்கு பாதிக்கப்பட்டிருக்கலாம் எனில் வங்கியின் அதிகாரப்பூர்வ வழி மூலம் பாதுகாக்கவும்.",
                "தேவைப்பட்டால் 1930 / cybercrime.gov.in இல் புகாரளிக்கவும்.",
            ],
        },
        "phishing_link": {
            "name": "சந்தேக இணைப்பு திறக்கப்பட்டது, விவரம் தரப்படவில்லை",
            "steps": [
                "பக்கத்தை மூடவும்; அதில் எந்தத் தகவலையும் உள்ளிடவோ எதையும் நிறுவவோ வேண்டாம்.",
                "தகவல் உள்ளிட்டிருந்தால் அதிகாரப்பூர்வ வழி மூலம் தொடர்பு கொண்டு பாதுகாப்பான சாதனத்தில் கடவுச்சொல்லை மாற்றவும்.",
                "சந்தேக சைபர் செயல்பாட்டை cybercrime.gov.in இல் புகாரளிக்கவும்.",
            ],
        },
        "upi_collect": {
            "name": "எதிர்பாராத UPI பணம் கேட்பு அல்லது ஆட்டோபே",
            "steps": [
                "கோரிக்கையை நிராகரிக்கவும்; பணம் பெற UPI PIN ஐ உள்ளிட வேண்டாம்.",
                "அதிகாரப்பூர்வ UPI செயலியில் கோரிக்கையைச் சரிபார்த்து தேவைப்பட்டால் வங்கி/செயலியில் புகாரளிக்கவும்.",
                "அனுமதியின்றி பணம் கழிக்கப்பட்டால் உடனே வங்கிக்குத் தெரிவித்து 1930 ஐ அழைக்கவும்.",
            ],
        },
        "identity_misuse": {
            "name": "ஆதார் அல்லது பான் தவறான பயன்பாட்டுச் சந்தேகம்",
            "steps": [
                "அதிகாரப்பூர்வ இணையதளத்தில் வரலாற்றைச் சரிபார்த்து, தேவைப்பட்டால் அடையாளச் சேவையைப் பூட்டவும் அல்லது புகாரளிக்கவும்.",
                "அதிகாரப்பூர்வ UIDAI/PAN உதவி மையத்தைத் தொடர்பு கொள்ளவும்; அழைப்பாளர்களிடம் OTP பகிர வேண்டாம்.",
                "பணம் அல்லது கணக்கு பாதிக்கப்பட்டிருந்தால் வங்கியைத் தொடர்பு கொண்டு 1930 இல் புகாரளிக்கவும்.",
            ],
        },
    },
    "hinglish": {
        "otp_shared": {
            "name": "OTP ya PIN share ho gaya",
            "steps": [
                "Bank ya service provider ke official app ya website se turant call/contact karke batayein.",
                "Agar paise kate hain ya fraud chal raha hai, to turant 1930 par call karein aur cybercrime.gov.in par report karein.",
                "Complaint acknowledgement aur transaction proof save rakhein.",
            ],
        },
        "money_sent": {
            "name": "Suspected fraudster ko paise bheje gaye",
            "steps": [
                "Apne bank ya payment app se turant contact karein aur transaction report karein.",
                "Turant 1930 par call karein aur portal par complaint complete karein.",
                "Transaction ID, time aur acknowledgement sambhal kar rakhein.",
            ],
        },
        "unauthorized_debit": {
            "name": "Bina permission bank ya card se paise kate",
            "steps": [
                "Bank ko official channel se turant inform karein aur acknowledgement maangein.",
                "Bank se affected card ya payment channel block karne ko kahein.",
                "Financial cyber fraud ki report 1930 aur cybercrime.gov.in par karein.",
            ],
        },
        "apk_installed": {
            "name": "Suspicious APK install ho gaya",
            "steps": [
                "Mobile data aur Wi-Fi turant band karein.",
                "App ko open na karein aur koi credentials na daalein; payment access risk ho to kisi trusted phone se bank ko inform karein.",
                "1930 / cybercrime.gov.in par report karein aur CERT-In guidance follow karein.",
            ],
        },
        "remote_access": {
            "name": "Screen-sharing ya remote-access app install ho gaya",
            "steps": [
                "Active remote session rokne ke liye mobile data aur Wi-Fi turant band karein.",
                "Kisi doosre trusted device se bank ko contact karein aur possible access report karein.",
                "Agar financial loss hua hai to 1930 par call karein aur cybercrime portal par report karein.",
            ],
        },
        "sim_suspension": {
            "name": "Suspected SIM swap ya achanak network band hona",
            "steps": [
                "Official website ya doosre phone se mobile operator ko contact karein aur service loss report karein.",
                "Bank ke official channel se contact karke accounts aur payment access secure karein.",
                "Agar koi unauthorized transaction hua hai to turant bank aur 1930 ko report karein.",
            ],
        },
        "account_takeover": {
            "name": "Email ya social account takeover",
            "steps": [
                "Trusted device se service ka official recovery page use karein aur password change karein.",
                "Agar linked financial account risk mein hai to bank ke official channel se secure karein.",
                "Zaroorat ho to 1930 / cybercrime.gov.in par financial cyber fraud report karein.",
            ],
        },
        "phishing_link": {
            "name": "Link open hua, details submit nahi ki",
            "steps": [
                "Page band karein; koi information enter na karein aur kuch install na karein.",
                "Agar credentials enter kiye the to official channel se contact karein aur trusted device se password change karein.",
                "Suspicious cyber activity cybercrime.gov.in par report karein.",
            ],
        },
        "upi_collect": {
            "name": "Unexpected UPI collect request ya mandate",
            "steps": [
                "Request decline karein; paise receive karne ke liye kabhi UPI PIN na daalein.",
                "Official UPI app mein request check karein aur zaroorat ho to bank/app mein complaint raise karein.",
                "Unauthorized debit ke liye turant bank ko batayein aur 1930 par call karein.",
            ],
        },
        "identity_misuse": {
            "name": "Aadhaar ya PAN misuse ka shak",
            "steps": [
                "Issuer ki official website par history check karein aur applicable ho to service lock ya report karein.",
                "Official UIDAI/PAN support channel se contact karein; callers ko OTP na dein.",
                "Agar paise ya account par asar pada hai to bank ko contact karein aur 1930 par report karein.",
            ],
        },
    },
}


def _normalize_language(language: str) -> str:
    return language if language in SUPPORTED_LANGUAGES else "en"


def _incident_payload(incident_id: str, language: str) -> dict[str, Any]:
    base = INCIDENTS_BY_ID[incident_id]
    if language == "en":
        return {"id": base["id"], "name": base["name"], "steps": list(base["steps"]), "source_urls": list(base["source_urls"])}
    localized = LOCALIZED_INCIDENTS[language][incident_id]
    return {"id": base["id"], "name": localized["name"], "steps": list(localized["steps"]), "source_urls": list(base["source_urls"])}


def _load_incident_vectors(client: Param2Client) -> dict[str, list[float]]:
    if VECTORS_PATH.exists():
        try:
            data = json.loads(VECTORS_PATH.read_text())
            if isinstance(data, dict) and all(row["id"] in data for row in INCIDENTS):
                return data
        except (json.JSONDecodeError, OSError):
            pass
    ids = [row["id"] for row in INCIDENTS]
    prompts = [INCIDENT_PROMPTS[incident_id] for incident_id in ids]
    vectors = client.embed(prompts)
    return dict(zip(ids, vectors))


def respond_for_incident(incident_id: str, language: str = "en") -> dict[str, Any]:
    """Return pre-written Madad steps for a known incident_id without calling any model."""
    if incident_id not in INCIDENTS_BY_ID:
        raise ValueError(f"Unknown incident_id: {incident_id}")
    lang = _normalize_language(language)
    payload = _incident_payload(incident_id, lang)
    return {
        "status": "matched",
        "language": lang,
        "message": MESSAGES[lang]["matched"],
        "incident_id": payload["id"],
        "incident_name": payload["name"],
        "steps": payload["steps"],
        "source_urls": payload["source_urls"],
        "what_next": MESSAGES[lang]["what_next"],
        "warn_family": MESSAGES[lang]["warn_family"],
        "helpline": "1930",
        "portal": "https://cybercrime.gov.in",
        "api_calls": 0,
    }


def respond(
    text: str,
    language: str = "en",
    client: Any = None,
    threshold: float = 0.72,
    margin: float = 0.04,
) -> dict[str, Any]:
    """Classify a post-incident description using Param 2 similarity and return guided steps."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Enter what happened to get help.")
    if len(text) > 2000:
        raise ValueError("Message is too long. Limit: 2000 characters.")

    lang = _normalize_language(language)
    active_client = client or Param2Client()
    incident_vectors = _load_incident_vectors(active_client)
    query_vector = active_client.embed([text])[0]

    ranked = sorted(
        ((cosine(query_vector, incident_vectors[row["id"]]), row["id"]) for row in INCIDENTS),
        key=lambda item: item[0],
        reverse=True,
    )
    top1_score, top1_id = ranked[0]
    top2_score, _ = ranked[1]

    options = [
        {
            "id": incident_id,
            "label": _incident_payload(incident_id, lang)["name"],
            "score": round(score, 4),
        }
        for score, incident_id in ranked[:3]
    ]

    api_calls = getattr(active_client, "api_calls", 0)

    if top1_score < threshold:
        return {
            "status": "uncertain",
            "language": lang,
            "message": MESSAGES[lang]["uncertain"],
            "question": MESSAGES[lang]["follow_up"],
            "options": options,
            "incident_id": None,
            "incident_name": None,
            "steps": [],
            "source_urls": [],
            "similarity": round(top1_score, 4),
            "helpline": "1930",
            "portal": "https://cybercrime.gov.in",
            "api_calls": api_calls,
        }

    if (top1_score - top2_score) < margin:
        return {
            "status": "clarify",
            "language": lang,
            "message": MESSAGES[lang]["clarify"],
            "question": MESSAGES[lang]["follow_up"],
            "options": options[:2],
            "incident_id": None,
            "incident_name": None,
            "steps": [],
            "source_urls": [],
            "similarity": round(top1_score, 4),
            "helpline": "1930",
            "portal": "https://cybercrime.gov.in",
            "api_calls": api_calls,
        }

    result = respond_for_incident(top1_id, lang)
    result["similarity"] = round(top1_score, 4)
    result["api_calls"] = api_calls
    return result
