"""
Extensible 22 Scheduled Indian Languages + English Registry for AgriConnect AI.
Full end-to-end STT/TTS/NLP workflows active for English, Hindi, and Kannada,
with Bhashini / AI4Bharat adapter hooks for all 22 scheduled Indian languages.
"""

from typing import Dict, List

SCHEDULED_LANGUAGES: List[Dict[str, str]] = [
    {"code": "en", "name": "English", "native": "English", "speech_code": "en-IN", "tier": "full", "provider": "WebSpeech/Whisper"},
    {"code": "hi", "name": "Hindi", "native": "हिन्दी", "speech_code": "hi-IN", "tier": "full", "provider": "Bhashini/AI4Bharat"},
    {"code": "kn", "name": "Kannada", "native": "ಕನ್ನಡ", "speech_code": "kn-IN", "tier": "full", "provider": "Bhashini/AI4Bharat"},
    {"code": "ta", "name": "Tamil", "native": "தமிழ்", "speech_code": "ta-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "te", "name": "Telugu", "native": "తెలుగు", "speech_code": "te-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "mr", "name": "Marathi", "native": "मराठी", "speech_code": "mr-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "bn", "name": "Bengali", "native": "বাংলা", "speech_code": "bn-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "gu", "name": "Gujarati", "native": "ગુજરાતી", "speech_code": "gu-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "ml", "name": "Malayalam", "native": "മലയാളം", "speech_code": "ml-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "pa", "name": "Punjabi", "native": "ਪੰਜਾਬੀ", "speech_code": "pa-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "or", "name": "Odia", "native": "ଓଡ଼ିଆ", "speech_code": "or-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "as", "name": "Assamese", "native": "অসমীয়া", "speech_code": "as-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "ur", "name": "Urdu", "native": "اردو", "speech_code": "ur-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "ne", "name": "Nepali", "native": "नेपाली", "speech_code": "ne-NP", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "kok", "name": "Konkani", "native": "कोंकणी", "speech_code": "kok-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "mai", "name": "Maithili", "native": "मैथिली", "speech_code": "mai-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "sd", "name": "Sindhi", "native": "سنڌي", "speech_code": "sd-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "sa", "name": "Sanskrit", "native": "संस्कृतम्", "speech_code": "sa-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "ks", "name": "Kashmiri", "native": "कॉशुर", "speech_code": "ks-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "doi", "name": "Dogri", "native": "डोगरी", "speech_code": "doi-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "mni", "name": "Manipuri", "native": "মৈতৈলোন্", "speech_code": "mni-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "brx", "name": "Bodo", "native": "बड़ो", "speech_code": "brx-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
    {"code": "sat", "name": "Santali", "native": "ᱥᱟᱱᱛᱟᱲᱤ", "speech_code": "sat-IN", "tier": "adapter", "provider": "Bhashini/AI4Bharat"},
]

LANGUAGE_MAP: Dict[str, Dict[str, str]] = {item["code"]: item for item in SCHEDULED_LANGUAGES}

LOCALIZED_RESPONSES: Dict[str, Dict[str, str]] = {
    "en": {
        "greeting": "Namaste! I am AI-KrishiSeva. Ask me about live mandi prices, which bid to accept, how to list crops, or payment & rewards.",
        "price_template": "For {crop} (Grade {grade}), current Agmarknet average is INR {avg:.0f}/quintal. ML forecast predicts INR {pred:.0f}/quintal ({trend}). Best mandi right now: {best_mandi} (INR {best_price:.0f}).",
        "bid_advice_accept": "Great offer! Your {crop} listing has a highest bid of INR {highest:.0f}, which is {pct:.1f}% above your reserve price (INR {min_price:.0f}) and strong against market trends. Accepting this bid is recommended.",
        "bid_advice_wait": "Your {crop} listing currently has INR {highest:.0f} against reserve INR {min_price:.0f}. Consider waiting for higher bids or checking {best_mandi} rates before accepting.",
        "bid_advice_none": "You have no active bids on {crop} yet. Set a competitive minimum price around INR {pred:.0f}/quintal to attract buyers quickly.",
        "list_guide": "To list a crop for free: 1) Open 'List New Crop', 2) Enter crop name, quantity, quality grade & minimum reserve price, 3) Upload a clear photo & submit. You earn +25 loyalty points instantly!",
        "payment_guide": "After you accept a bid, the winning buyer uploads their payment screenshot and UTR number. Once Admin verifies the UTR, the deal completes and you earn +150 loyalty points!",
        "rewards_info": "You currently have {points} loyalty points. Remember: points are non-cash, non-loan rewards redeemable for extra discounts on seeds, fertilizers, and tools in the Equipment Marketplace.",
        "dashboard_summary": "Namaste {name}! You have {open_count} active crop listings, highest live bid is {highest_bid} rupees, withdrawable earnings are {available} rupees, and you have {points} loyalty points.",
        "earnings_summary": "Your verified crop earnings available to withdraw are {available} rupees, with {pending} rupees pending admin verification. Opening your Earnings and Withdraw panel.",
        "voice_crop_filled": "Filled your crop form: {quantity} {unit} of {crop} (Grade {grade}) with minimum price {min_price} rupees. Please review and tap Publish Crop to confirm.",
        "voice_crop_missing_price": "I filled {quantity} {unit} of {crop} in the form. Minimum reserve price was not mentioned. Sample reference is around {suggested_price} rupees. Please enter your minimum price and tap Publish Crop to confirm.",
        "voice_crop_missing_qty": "I detected {crop}, please tell me the quantity in quintals and minimum price so I can fill the form.",
        "equipment_nav": "Opening the Equipment Marketplace. You can use your {points} loyalty points for extra discounts on seeds, fertilizers, and tools.",
        "login_help": "To sign in or register free as a farmer: Step 1, enter your 10-digit mobile number. Step 2, enter your 12-digit Aadhaar card number. Step 3, tap Request OTP and enter the 6-digit code.",
        "demand_forecast_template": "Demand forecast for {crop}: {demand_level} (score {score} out of 100), projected 7-day demand is {tonnes} tonnes. Recommendation: {action}. Best mandi: {best_mandi} at INR {best_price:.0f}/quintal.",
    },
    "hi": {
        "greeting": "नमस्ते! मैं AI-KrishiSeva हूँ। मुझसे मंडी के ताज़ा भाव, कौन-सी बोली स्वीकार करें, फसल कैसे सूचीबद्ध करें, या भुगतान और रिवॉर्ड पॉइंट्स के बारे में पूछें।",
        "price_template": "{crop} (ग्रेड {grade}) का वर्तमान Agmarknet औसत भाव ₹{avg:.0f}/क्विंटल है। ML अनुमान के अनुसार संभावित भाव ₹{pred:.0f}/क्विंटल ({trend}) है। अभी सबसे अच्छी मंडी: {best_mandi} (₹{best_price:.0f})।",
        "bid_advice_accept": "बहुत बढ़िया प्रस्ताव! आपकी {crop} फसल पर सबसे ऊँची बोली ₹{highest:.0f} है, जो आपके न्यूनतम मूल्य ₹{min_price:.0f} से {pct:.1f}% अधिक है। इसे स्वीकार करना लाभदायक रहेगा।",
        "bid_advice_wait": "आपकी {crop} फसल पर अभी ₹{highest:.0f} की बोली है (न्यूनतम ₹{min_price:.0f})। थोड़ी प्रतीक्षा करें या {best_mandi} मंडी के भाव देखें।",
        "bid_advice_none": "अभी आपकी {crop} फसल पर कोई सक्रिय बोली नहीं है। तेज़ी से खरीदार आकर्षित करने के लिए न्यूनतम मूल्य लगभग ₹{pred:.0f}/क्विंटल रखें।",
        "list_guide": "मुफ़्त में फसल सूचीबद्ध करने के लिए: 1) 'List New Crop' खोलें, 2) फसल का नाम, मात्रा, गुणवत्ता ग्रेड और न्यूनतम मूल्य भरें, 3) फ़ोटो अपलोड कर सबमिट करें। तुरंत +25 रिवॉर्ड पॉइंट्स मिलेंगे!",
        "payment_guide": "बोली स्वीकार करने के बाद खरीदार भुगतान का स्क्रीनशॉट और UTR नंबर अपलोड करता है। एडमिन द्वारा UTR सत्यापित होते ही बिक्री पूरी होगी और आपको +150 रिवॉर्ड पॉइंट्स मिलेंगे!",
        "rewards_info": "आपके पास अभी {points} लॉयल्टी पॉइंट्स हैं। ध्यान दें: ये नकद या ऋण नहीं हैं; आप इन्हें उपकरण बाज़ार में बीज, खाद और औज़ारों पर छूट के लिए उपयोग कर सकते हैं।",
        "dashboard_summary": "नमस्ते {name}! आपकी {open_count} फसलें नीलामी के लिए खुली हैं, सबसे ऊँची बोली {highest_bid} रुपये है, निकालने योग्य कमाई {available} रुपये है, और आपके पास {points} लॉयल्टी पॉइंट्स हैं।",
        "earnings_summary": "आपकी सत्यापित कमाई {available} रुपये निकालने के लिए तैयार है, और {pending} रुपये एडमिन सत्यापन के लिए बाकी हैं। कमाई और निकासी पैनल खोला जा रहा है।",
        "voice_crop_filled": "आपकी फसल की जानकारी भर दी गई है: {quantity} {unit} {crop} (ग्रेड {grade}), न्यूनतम मूल्य {min_price} रुपये। कृपया जांच कर 'Publish Crop' बटन दबाकर पुष्टि करें।",
        "voice_crop_missing_price": "फॉर्म में {quantity} {unit} {crop} भर दिया गया है। आपने न्यूनतम मूल्य नहीं बताया है। सैंपल संदर्भ के अनुसार अनुमानित मूल्य लगभग {suggested_price} रुपये है। कृपया न्यूनतम मूल्य भरकर 'Publish Crop' दबाएं।",
        "voice_crop_missing_qty": "मैंने {crop} पहचाना है, कृपया क्विंटल में मात्रा और न्यूनतम मूल्य बताएं।",
        "equipment_nav": "उपकरण बाज़ार खोला जा रहा है। आप बीज, खाद और औज़ारों पर छूट के लिए अपने {points} लॉयल्टी पॉइंट्स का उपयोग कर सकते हैं।",
        "login_help": "किसान लॉगिन या मुफ़्त पंजीकरण के लिए: पहले अपना 10 अंकों का मोबाइल नंबर डालें, फिर 12 अंकों का आधार नंबर डालें, और 'Request OTP' दबाकर 6 अंकों का OTP भरें।",
        "demand_forecast_template": "{crop} की मांग का अनुमान: {demand_level} (स्कोर {score}/100), अगले 7 दिनों की संभावित मांग {tonnes} टन है। सलाह: {action}। सबसे अच्छी मंडी: {best_mandi} (₹{best_price:.0f}/क्विंटल)।",
    },
    "kn": {
        "greeting": "ನಮಸ್ಕಾರ! ನಾನು AI-KrishiSeva. ಮಾರುಕಟ್ಟೆ ಬೆಲೆಗಳು, ಯಾವ ಬಿಡ್ ಒಪ್ಪಿಕೊಳ್ಳಬೇಕು, ಬೆಳೆ ಪಟ್ಟಿ ಮಾಡುವುದು ಹೇಗೆ, ಅಥವಾ ಪಾವತಿ ಮತ್ತು ರಿವಾರ್ಡ್ ಪಾಯಿಂಟ್‌ಗಳ ಬಗ್ಗೆ ಕೇಳಿ.",
        "price_template": "{crop} (ಗ್ರೇಡ್ {grade}) ಗೆ ಪ್ರಸ್ತುತ Agmarknet ಸರಾಸರಿ ಬೆಲೆ ₹{avg:.0f}/ಕ್ವಿಂಟಾಲ್ ಆಗಿದೆ. ML ಮುನ್ಸೂಚನೆ ₹{pred:.0f}/ಕ್ವಿಂಟಾಲ್ ({trend}) ತೋರಿಸುತ್ತಿದೆ. ಉತ್ತಮ ಮಂಡಿ: {best_mandi} (₹{best_price:.0f}).",
        "bid_advice_accept": "ಅತ್ಯುತ್ತಮ ಬಿಡ್! ನಿಮ್ಮ {crop} ಬೆಳೆಗೆ ಗರಿಷ್ಠ ಬಿಡ್ ₹{highest:.0f} ಬಂದಿದೆ, ಇದು ನಿಮ್ಮ ಕನಿಷ್ಠ ಬೆಲೆ ₹{min_price:.0f} ಕ್ಕಿಂತ {pct:.1f}% ಹೆಚ್ಚಾಗಿದೆ. ಈ ಬಿಡ್ ಒಪ್ಪಿಕೊಳ್ಳುವುದು ಉತ್ತಮ.",
        "bid_advice_wait": "ನಿಮ್ಮ {crop} ಬೆಳೆಗೆ ಪ್ರಸ್ತುತ ₹{highest:.0f} ಬಿಡ್ ಇದೆ (ಕನಿಷ್ಠ ₹{min_price:.0f}). ಹೆಚ್ಚಿನ ಬಿಡ್‌ಗಾಗಿ ಕಾಯಿರಿ ಅಥವಾ {best_mandi} ಮಂಡಿ ದರವನ್ನು ಪರಿಶೀಲಿಸಿ.",
        "bid_advice_none": "ನಿಮ್ಮ {crop} ಬೆಳೆಗೆ ಇನ್ನೂ ಯಾವುದೇ ಬಿಡ್ ಬಂದಿಲ್ಲ. ಖರೀದಿದಾರರನ್ನು ಸೆಳೆಯಲು ಕನಿಷ್ಠ ಬೆಲೆಯನ್ನು ₹{pred:.0f}/ಕ್ವಿಂಟಾಲ್ ಸುತ್ತ ಇಡಿ.",
        "list_guide": "ಉಚಿತವಾಗಿ ಬೆಳೆ ಪಟ್ಟಿ ಮಾಡಲು: 1) 'List New Crop' ತೆರೆಯಿರಿ, 2) ಬೆಳೆ ಹೆಸರು, ಪ್ರಮಾಣ, ಗುಣಮಟ್ಟ ಮತ್ತು ಕನಿಷ್ಠ ಬೆಲೆ ನಮೂದಿಸಿ, 3) ಫೋಟೋ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ. ತಕ್ಷಣ +25 ರಿವಾರ್ಡ್ ಪಾಯಿಂಟ್‌ಗಳು ಸಿಗುತ್ತವೆ!",
        "payment_guide": "ನೀವು ಬಿಡ್ ಒಪ್ಪಿಕೊಂಡ ನಂತರ ಖರೀದಿದಾರರು ಪಾವತಿ ಸ್ಕ್ರೀನ್‌ಶಾಟ್ ಮತ್ತು UTR ಸಂಖ್ಯೆಯನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡುತ್ತಾರೆ. ಅಡ್ಮಿನ್ ಪರಿಶೀಲಿಸಿದ ನಂತರ ನಿಮಗೆ +150 ರಿವಾರ್ಡ್ ಪಾಯಿಂಟ್‌ಗಳು ಸಿಗುತ್ತವೆ!",
        "rewards_info": "ನಿಮ್ಮಲ್ಲಿ ಪ್ರಸ್ತುತ {points} ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್‌ಗಳಿವೆ. ಇವು ಸಾಲ ಅಥವಾ ನಗದು ಅಲ್ಲ; ಬೀಜ, ಗೊಬ್ಬರ ಮತ್ತು ಕೃಷಿ ಉಪಕರಣಗಳ ಮೇಲೆ ರಿಯಾಯಿತಿ ಪಡೆಯಲು ಬಳಸಬಹುದು.",
        "dashboard_summary": "ನಮಸ್ಕಾರ {name}! ನಿಮ್ಮ {open_count} ಬೆಳೆ ಪಟ್ಟಿಗಳು ಸಕ್ರಿಯವಾಗಿವೆ, ಗರಿಷ್ಠ ಬಿಡ್ {highest_bid} ರೂಪಾಯಿ, ಹಿಂಪಡೆಯಬಹುದಾದ ಗಳಿಕೆ {available} ರೂಪಾಯಿ, ಮತ್ತು {points} ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್‌ಗಳಿವೆ.",
        "earnings_summary": "ನೀವು ಹಿಂಪಡೆಯಲು {available} ರೂಪಾಯಿ ಲಭ್ಯವಿದೆ, ಮತ್ತು {pending} ರೂಪಾಯಿ ಅಡ್ಮಿನ್ ಪರಿಶೀಲನೆಯಲ್ಲಿದೆ. ಗಳಿಕೆ ಮತ್ತು ಹಣ ಹಿಂಪಡೆಯುವ ವಿಭಾಗವನ್ನು ತೆರೆಯಲಾಗುತ್ತಿದೆ.",
        "voice_crop_filled": "ನಿಮ್ಮ ಬೆಳೆ ವಿವರಗಳನ್ನು ತುಂಬಲಾಗಿದೆ: {quantity} {unit} {crop} (ಗ್ರೇಡ್ {grade}), ಕನಿಷ್ಠ ಬೆಲೆ {min_price} ರೂಪಾಯಿ. ದಯವಿಟ್ಟು ಪರಿಶೀಲಿಸಿ 'Publish Crop' ಬಟನ್ ಒತ್ತಿ ದೃಢೀಕರಿಸಿ.",
        "voice_crop_missing_price": "ಫಾರ್ಮ್‌ನಲ್ಲಿ {quantity} {unit} {crop} ತುಂಬಲಾಗಿದೆ. ಕನಿಷ್ಠ ಬೆಲೆ ತಿಳಿಸಿಲ್ಲ; ಮಾದರಿ ದರ ಸುಮಾರು {suggested_price} ರೂಪಾಯಿ ಆಗಿದೆ. ದಯವಿಟ್ಟು ಕನಿಷ್ಠ ಬೆಲೆ ನಮೂದಿಸಿ 'Publish Crop' ಒತ್ತಿ ದೃಢೀಕರಿಸಿ.",
        "voice_crop_missing_qty": "ನಾನು {crop} ಗುರುತಿಸಿದ್ದೇನೆ, ದಯವಿಟ್ಟು ಕ್ವಿಂಟಾಲ್ ಪ್ರಮಾಣ ಮತ್ತು ಕನಿಷ್ಠ ಬೆಲೆಯನ್ನು ಹೇಳಿ.",
        "equipment_nav": "ಕೃಷಿ ಉಪಕರಣ ಮಾರುಕಟ್ಟೆ ತೆರೆಯಲಾಗುತ್ತಿದೆ. ಬೀಜ ಮತ್ತು ಗೊಬ್ಬರಗಳ ಮೇಲೆ ರಿಯಾಯಿತಿ ಪಡೆಯಲು ನಿಮ್ಮ {points} ಪಾಯಿಂಟ್‌ಗಳನ್ನು ಬಳಸಬಹುದು.",
        "login_help": "ರೈತ ಲಾಗಿನ್ ಅಥವಾ ಉಚಿತ ನೋಂದಣಿಗಾಗಿ: 1) ನಿಮ್ಮ 10 ಅಂಕಿಯ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ನಮೂದಿಸಿ, 2) 12 ಅಂಕಿಯ ಆಧಾರ್ ಸಂಖ್ಯೆ ನಮೂದಿಸಿ, 3) 'Request OTP' ಒತ್ತಿ 6 ಅಂಕಿಯ OTP ಹಾಕಿ.",
        "demand_forecast_template": "{crop} ಬೇಡಿಕೆ ಮುನ್ಸೂಚನೆ: {demand_level} (ಅಂಕ {score}/100), ಮುಂದಿನ 7 ದಿನಗಳ ಬೇಡಿಕೆ {tonnes} ಟನ್. ಸಲಹೆ: {action}. ಉತ್ತಮ ಮಂಡಿ: {best_mandi} (₹{best_price:.0f}/ಕ್ವಿಂಟಾಲ್).",
    },
}


def get_language_meta(lang_code: str) -> Dict[str, str]:
    return LANGUAGE_MAP.get(lang_code, LANGUAGE_MAP["en"])


def get_template(lang_code: str, key: str) -> str:
    lang_bundle = LOCALIZED_RESPONSES.get(lang_code) or LOCALIZED_RESPONSES["en"]
    return lang_bundle.get(key) or LOCALIZED_RESPONSES["en"][key]
