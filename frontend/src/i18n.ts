import type { AppLanguage } from './types';

export interface TourStepText {
  target: string;
  title: string;
  body: string;
}

export interface UIStrings {
  welcome: string;
  offlineMode: string;
  aiModePrefix: string;
  backendDisconnected: string;
  muteVoice: string;
  unmuteVoice: string;
  normalSpeed: string;
  slowerSpeed: string;
  newSession: string;
  tourAria: string;
  tour: string;
  backToMealmate: string;
  eyebrow: string;
  headline: string;
  speakingMicOpen: string;
  speakingTapToInterrupt: string;
  thinking: string;
  listeningHandsFree: string;
  listening: string;
  stop: string;
  outdatedOptions: string;
  turnOffHandsFree: string;
  speechLangAria: string;
  placeholder: string;
  foodRequestAria: string;
  send: string;
  hearingPrefix: string;
  micHandsFreeHint: string;
  micListeningHint: string;
  handsFreeOpen: string;
  suggestionChipsAria: string;
  suggestionChips: string[];
  locating: string;
  locationActive: string;
  useMyLocation: string;
  closeAddresses: string;
  addAddressesBtn: string;
  myAddressesTitle: string;
  labelPlaceholder: string;
  notePlaceholder: string;
  save: string;
  prefsLabel: string;
  vegOnly: string;
  jain: string;
  noOnionGarlic: string;
  dataSource: string;
  simulated: string;
  liveSwiggyMcp: string;
  swiggyConnected: string;
  disconnect: string;
  connectSwiggy: string;
  liveCheckoutNote: string;
  demoOutage: string;
  swiggyDown: string;
  swiggyUp: string;
  demoOrderPlaced: string;
  orderLabel: string;
  noRealOrderNote: string;
  swiggyOptionsTitle: string;
  foundSuffix: string;
  cheapest: string;
  simulatedTag: string;
  minUnit: string;
  kmAway: string;
  breakdown: string;
  foodLabel: string;
  delivery: string;
  platformFee: string;
  packaging: string;
  taxGst: string;
  discount: string;
  selectOption: string;
  simulatedResultsTitle: string;
  simulatedResultsHint: string;
  replaceCartPrompt: string;
  confirmAddressPrompt: string;
  yes: string;
  keep: string;
  change: string;
  yourCart: string;
  deliveringTo: string;
  changeLink: string;
  undo: string;
  total: string;
  itemsSuffix: string;
  simulatedDemoCheckout: string;
  selectAddressBelow: string;
  placeBtn: string;
  addHint: string;
  confirmBtn: string;
  cancelBtn: string;
  noReal: string;
  footerDisclaimer: string;
  tourSteps: TourStepText[];
  dabba: {
    title: string;
    orderFood: string;
    comingSoonSwiggy: string;
    demoAvailable: string;
    verifiedKitchen: string;
    plan: {
      weekly: string;
      monthly: string;
      select: string;
    };
    price: {
      allInclusive: string;
      whatsIncluded: string;
      whatsIncludedNote: string;
    };
    credits: {
      balance: string;
      topUp: string;
    };
    menu: {
      title: string;
      vote: string;
      votesSuffix: string;
    };
    squad: {
      title: string;
      join: string;
      create: string;
      placeholder: string;
      members: string;
    };
    dropPoint: {
      select: string;
    };
    subscription: {
      active: string;
      mealsLeft: string;
      pauseResume: string;
      nextDelivery: string;
    };
    checkout: {
      reassurance: string;
      confirmSubscribe: string;
    };
    suggestions: string[];
  };
  identity: {
    title: string;
    subtitle: string;
    phoneLabel: string;
    phonePlaceholder: string;
    displayNameLabel: string;
    demoNote: string;
    submit: string;
    created: string;
    welcomeBack: string;
    signOut: string;
    signIn: string;
    sendOtp: string;
    otpLabel: string;
    otpPlaceholder: string;
    verifyOtp: string;
    resendOtp: string;
    changeNumber: string;
    demoOtpHint: string;
  };
  menuStore: {
    pickedForYou: string;
    browseMenu: string;
    searchPlaceholder: string;
    allCuisines: string;
    allDiets: string;
    vegOnlyFilter: string;
    nonVegFilter: string;
    allBudgets: string;
    under150: string;
    under200: string;
    under300: string;
    addBtn: string;
    emptyFilter: string;
    replacePrompt: string;
    replaceConfirm: string;
    replaceCancel: string;
    tastePrefsLabel: string;
    spiceAny: string;
    spiceMild: string;
    spiceMedium: string;
    spiceHot: string;
    jainTag: string;
    proteinSuffix: string;
  };
  aiBubble: {
    askAi: string;
    openAssistant: string;
    dockCorner: string;
    flowToggleLabel: string;
    flowOn: string;
    flowOff: string;
    flowOnHint: string;
    flowOffHint: string;
    dockedDone: string;
  };
}

export const UI_STRINGS: Record<AppLanguage, UIStrings> = {
  'en-IN': {
    welcome: 'What would you like to eat?',
    offlineMode: 'Key not set · offline mode',
    aiModePrefix: 'AI mode',
    backendDisconnected: 'Backend disconnected',
    muteVoice: 'Mute assistant voice',
    unmuteVoice: 'Unmute assistant voice',
    normalSpeed: 'Normal speech speed',
    slowerSpeed: 'Slower speech speed',
    newSession: 'Start new session',
    tourAria: 'How it works tour',
    tour: 'Tour',
    backToMealmate: 'BACK TO MEALMATE',
    eyebrow: 'YOUR FOOD ASSISTANT',
    headline: "TELL US WHAT YOU'RE HUNGRY FOR.",
    speakingMicOpen: 'Speaking... (tap mic or speak loudly to interrupt)',
    speakingTapToInterrupt: 'Speaking... (tap mic or speak loudly to interrupt)',
    thinking: 'Thinking...',
    listeningHandsFree: 'Hands-free mic open — speak naturally',
    listening: 'Listening...',
    stop: 'Stop',
    outdatedOptions: 'Outdated options',
    turnOffHandsFree: 'Turn off always-open voice mode',
    speechLangAria: 'Speech recognition language',
    placeholder: 'Type your food request...',
    foodRequestAria: 'Food request',
    send: 'SEND',
    hearingPrefix: 'Hearing',
    micHandsFreeHint: 'Hands-free mic open — speak naturally (auto-sends after pause)',
    micListeningHint: 'Listening... speak naturally (auto-sends after pause)',
    handsFreeOpen: 'Hands-free mic open',
    suggestionChipsAria: 'Suggestion chips',
    suggestionChips: [
      'Veg biryani under 200',
      'I want masala dosa',
      'Paneer butter masala under 250',
      'Add 2 veg biryani to cart',
    ],
    locating: 'Locating...',
    locationActive: 'Location active',
    useMyLocation: 'Use my location',
    closeAddresses: 'Close addresses',
    addAddressesBtn: '+ My addresses',
    myAddressesTitle: 'My addresses (saved on this device only)',
    labelPlaceholder: 'Label (e.g. Hostel)',
    notePlaceholder: 'Optional street/room note',
    save: 'Save',
    prefsLabel: 'Prefs:',
    vegOnly: 'Veg only',
    jain: 'Jain',
    noOnionGarlic: 'No onion-garlic',
    dataSource: 'Data source:',
    simulated: 'Simulated',
    liveSwiggyMcp: 'Live Swiggy MCP',
    swiggyConnected: 'Swiggy Connected',
    disconnect: 'Disconnect',
    connectSwiggy: 'Connect Swiggy (OAuth)',
    liveCheckoutNote: 'Search & cart preview only — checkout stays simulated.',
    demoOutage: 'Demo outage:',
    swiggyDown: 'Swiggy down',
    swiggyUp: 'Swiggy up',
    demoOrderPlaced: 'DEMO ORDER PLACED',
    orderLabel: 'Order',
    noRealOrderNote: 'No real order or payment takes place. Simulated confirmation only.',
    swiggyOptionsTitle: 'SWIGGY OPTIONS (SIMULATED)',
    foundSuffix: 'found',
    cheapest: 'CHEAPEST',
    simulatedTag: 'SIMULATED',
    minUnit: 'min',
    kmAway: 'km away',
    breakdown: 'Breakdown',
    foodLabel: 'Food',
    delivery: 'Delivery',
    platformFee: 'Platform fee',
    packaging: 'Packaging',
    taxGst: 'Tax (GST)',
    discount: 'Discount',
    selectOption: 'SELECT OPTION',
    simulatedResultsTitle: 'SIMULATED SWIGGY RESULTS',
    simulatedResultsHint:
      'Ask for a dish (and your delivery area like Hostel or Home) to see ranked Swiggy options with final prices here.',
    replaceCartPrompt: 'Replace your current cart with the new restaurant?',
    confirmAddressPrompt: 'Confirm delivery address?',
    yes: 'Yes',
    keep: 'Keep',
    change: 'Change',
    yourCart: 'YOUR CART',
    deliveringTo: 'Delivering to:',
    changeLink: '(change)',
    undo: 'Undo',
    total: 'Total',
    itemsSuffix: 'item(s)',
    simulatedDemoCheckout: 'SIMULATED DEMO CHECKOUT',
    selectAddressBelow: 'Select an address below',
    placeBtn: 'PLACE DEMO ORDER',
    addHint: 'Add an item first',
    confirmBtn: 'CONFIRM DEMO ORDER',
    cancelBtn: 'CANCEL',
    noReal: 'No real order or payment takes place.',
    footerDisclaimer: 'All restaurants, dishes and prices are simulated. Not real Swiggy data.',
    tourSteps: [
      {
        target: 'language',
        title: '1. Choose your language',
        body: 'Switch between English, हिन्दी, or मराठी — or speak naturally in Hinglish/Marathlish and MealMate auto-detects it.',
      },
      {
        target: 'ai-dock',
        title: '2. Open the AI Assistant',
        body: 'Tap the corner Ask AI button anytime while browsing to open the voice & chat assistant. Clicking Next opens it for you.',
      },
      {
        target: 'mic',
        title: '3. Hands-free voice orb',
        body: 'Tap the mic once to keep it open. Speak naturally (auto-sends after a pause), or tap the mic/Stop to interrupt anytime.',
      },
      {
        target: 'ai-settings',
        title: '4. Assistant Settings',
        body: 'Tap the gear icon inside the assistant to change your address, speech recogniser (Browser / Local Whisper), or data source.',
      },
      {
        target: 'location',
        title: '5. Delivery address & ranking',
        body: 'Use your live location or pick Hostel, Home, or Office to rank nearby options and save your delivery address.',
      },
      {
        target: 'datasource',
        title: '6. Simulated vs Live Swiggy MCP',
        body: 'Browse simulated options with full fee breakdowns, or connect Swiggy OAuth for live search & cart preview. Checkout stays simulated.',
      },
    ],
    dabba: {
      title: 'Campus Dabba',
      orderFood: 'Order Food',
      comingSoonSwiggy: 'Coming soon to Swiggy — demo available',
      demoAvailable: 'Demo available',
      verifiedKitchen: 'Verified Kitchen',
      plan: {
        weekly: 'Weekly Plan',
        monthly: 'Monthly Plan',
        select: 'SELECT PLAN',
      },
      price: {
        allInclusive: 'All-inclusive ✓',
        whatsIncluded: "What's included?",
        whatsIncludedNote: 'baked in, not added on.',
      },
      credits: {
        balance: 'Credits balance',
        topUp: '+ Top up ₹110',
      },
      menu: {
        title: 'This Week Menu & Votes',
        vote: 'Vote',
        votesSuffix: 'votes',
      },
      squad: {
        title: 'Dabba Squad',
        join: 'Join Squad',
        create: 'Create Squad',
        placeholder: '6-char code (e.g. ABC123)',
        members: 'members',
      },
      dropPoint: {
        select: 'Select Campus Drop Point',
      },
      subscription: {
        active: 'Active Dabba Subscription',
        mealsLeft: 'meals remaining',
        pauseResume: 'Pause / Resume',
        nextDelivery: 'Drop window',
      },
      checkout: {
        reassurance: 'All-inclusive ✓ · No platform fee · No GST surprise',
        confirmSubscribe: 'CONFIRM DEMO SUBSCRIPTION',
      },
      suggestions: [
        'Weekly dabba subscribe karo',
        'Is hafte ka menu',
        'Kitne credits bache',
        'Drop at Hostel Gate 2',
      ],
    },
    identity: {
      title: 'Link your mobile number',
      subtitle: 'Keep your Campus Dabba credits & subscription across devices.',
      phoneLabel: 'Mobile Number',
      phonePlaceholder: '+91 98765 43210',
      displayNameLabel: 'Name (optional)',
      demoNote: 'No OTP for demo — in production this sends an SMS code.',
      submit: 'Continue to Campus Dabba',
      created: 'Account created! Your Dabba credits are linked.',
      welcomeBack: 'Welcome back, {name}! {n} credits restored.',
      signOut: 'Sign out',
      signIn: 'Sign in',
      sendOtp: 'Send OTP',
      otpLabel: 'Enter 6-digit OTP',
      otpPlaceholder: '6-digit code',
      verifyOtp: 'Verify & Sign in',
      resendOtp: 'Resend OTP',
      changeNumber: 'Change number',
      demoOtpHint: 'Demo OTP (no SMS key set): {otp}',
    },
    menuStore: {
      pickedForYou: 'Picked for you',
      browseMenu: 'Swiggy Menu (Simulated)',
      searchPlaceholder: 'Search dishes, restaurants, cuisines...',
      allCuisines: 'All Cuisines',
      allDiets: 'All',
      vegOnlyFilter: 'Veg',
      nonVegFilter: 'Non-Veg',
      allBudgets: 'Any Price',
      under150: 'Under ₹150',
      under200: 'Under ₹200',
      under300: 'Under ₹300',
      addBtn: '+ ADD',
      emptyFilter: 'No dishes match those filters. Try clearing one.',
      replacePrompt: 'Cart has items from {current}. Replace with {item} from {next}?',
      replaceConfirm: 'Replace Cart',
      replaceCancel: 'Keep Current',
      tastePrefsLabel: 'Spice Cap',
      spiceAny: 'Any Spice',
      spiceMild: 'Mild',
      spiceMedium: 'Medium',
      spiceHot: 'Hot',
      jainTag: 'Jain',
      proteinSuffix: 'g protein',
    },
    aiBubble: {
      askAi: 'Ask AI',
      openAssistant: 'Open AI Assistant',
      dockCorner: 'Minimize',
      flowToggleLabel: 'AI Action Flow',
      flowOn: 'Show Flow',
      flowOff: 'Direct Add',
      flowOnHint: 'Watch AI glide & click on screen',
      flowOffHint: 'Instant direct updates',
      dockedDone: 'Action complete',
    },
  },
  'hi-IN': {
    welcome: 'आप क्या खाना चाहेंगे?',
    offlineMode: 'कुंजी सेट नहीं · ऑफ़लाइन मोड',
    aiModePrefix: 'AI मोड',
    backendDisconnected: 'बैकएंड कनेक्ट नहीं है',
    muteVoice: 'सहायक आवाज़ म्यूट करें',
    unmuteVoice: 'सहायक आवाज़ चालू करें',
    normalSpeed: 'सामान्य बोलने की गति',
    slowerSpeed: 'धीमी बोलने की गति',
    newSession: 'नया सत्र शुरू करें',
    tourAria: 'यह कैसे काम करता है टूर',
    tour: 'टूर',
    backToMealmate: 'मीलमेट पर वापस जाएं',
    eyebrow: 'आपका फ़ूड असिस्टेंट',
    headline: 'बताइए आपको क्या खाने का मन है।',
    speakingMicOpen: 'बोल रहे हैं... (रोकने के लिए माइक दबाएं या ज़ोर से बोलें)',
    speakingTapToInterrupt: 'बोल रहे हैं... (रोकने के लिए माइक दबाएं या ज़ोर से बोलें)',
    thinking: 'सोच रहे हैं...',
    listeningHandsFree: 'हैंड्स-फ़्री माइक चालू है — स्वाभाविक रूप से बोलें',
    listening: 'सुन रहे हैं...',
    stop: 'रोकें',
    outdatedOptions: 'पुराने विकल्प',
    turnOffHandsFree: 'ऑलवेज़-ओपन वॉइस मोड बंद करें',
    speechLangAria: 'बोलने की पहचान भाषा',
    placeholder: 'अपना ऑर्डर लिखें...',
    foodRequestAria: 'खाने का अनुरोध',
    send: 'भेजें',
    hearingPrefix: 'सुनाई दिया',
    micHandsFreeHint: 'हैंड्स-फ़्री माइक चालू — बोलें (रुकने पर अपने-आप भेजेगा)',
    micListeningHint: 'सुन रहे हैं... बोलें (रुकने पर अपने-आप भेजेगा)',
    handsFreeOpen: 'हैंड्स-फ़्री माइक चालू',
    suggestionChipsAria: 'सुझाव प्रॉम्प्ट',
    suggestionChips: [
      'मुझे 150 के अंदर पनीर चाहिए',
      '200 रुपये के अंदर वेज बिरयानी',
      'मुझे मसाला डोसा चाहिए',
      'कार्ट में दो बिरयानी जोड़ें',
    ],
    locating: 'लोकेशन ढूंढ रहे हैं...',
    locationActive: 'लोकेशन सक्रिय',
    useMyLocation: 'मेरी लोकेशन इस्तेमाल करें',
    closeAddresses: 'पते बंद करें',
    addAddressesBtn: '+ मेरे पते',
    myAddressesTitle: 'मेरे पते (केवल इसी डिवाइस पर सहेजे गए)',
    labelPlaceholder: 'लेबल (जैसे Hostel)',
    notePlaceholder: 'गली/कमरे का नोट (वैकल्पिक)',
    save: 'सहेजें',
    prefsLabel: 'पसंद:',
    vegOnly: 'सिर्फ़ वेज',
    jain: 'जैन',
    noOnionGarlic: 'बिना प्याज़-लहसुन',
    dataSource: 'डेटा स्रोत:',
    simulated: 'सिमुलेटेड',
    liveSwiggyMcp: 'लाइव स्विगी MCP',
    swiggyConnected: 'स्विगी कनेक्टेड',
    disconnect: 'डिस्कनेक्ट',
    connectSwiggy: 'स्विगी कनेक्ट करें (OAuth)',
    liveCheckoutNote: 'केवल खोज और कार्ट पूर्वावलोकन — चेकआउट सिमुलेटेड रहेगा।',
    demoOutage: 'डेमो आउटेज:',
    swiggyDown: 'स्विगी बंद',
    swiggyUp: 'स्विगी चालू',
    demoOrderPlaced: 'डेमो ऑर्डर हो गया',
    orderLabel: 'ऑर्डर',
    noRealOrderNote: 'कोई असली ऑर्डर या पेमेंट नहीं होता है। केवल सिमुलेटेड पुष्टि।',
    swiggyOptionsTitle: 'स्विगी विकल्प (सिमुलेटेड)',
    foundSuffix: 'मिले',
    cheapest: 'सबसे सस्ता',
    simulatedTag: 'सिमुलेटेड',
    minUnit: 'मिनट',
    kmAway: 'किमी दूर',
    breakdown: 'शुल्क विवरण',
    foodLabel: 'खाना',
    delivery: 'डिलीवरी',
    platformFee: 'प्लेटफ़ॉर्म शुल्क',
    packaging: 'पैकेजिंग',
    taxGst: 'टैक्स (GST)',
    discount: 'छूट',
    selectOption: 'विकल्प चुनें',
    simulatedResultsTitle: 'सिमुलेटेड स्विगी परिणाम',
    simulatedResultsHint:
      'अंतिम कीमतों के साथ रैंक किए गए स्विगी विकल्प देखने के लिए किसी डिश (और Hostel या Home जैसा डिलीवरी पता) के बारे में पूछें।',
    replaceCartPrompt: 'क्या मौजूदा कार्ट को नए रेस्टोरेंट से बदलें?',
    confirmAddressPrompt: 'डिलीवरी का पता कन्फर्म करें?',
    yes: 'हाँ',
    keep: 'रखें',
    change: 'बदलें',
    yourCart: 'आपका कार्ट',
    deliveringTo: 'डिलीवरी पता:',
    changeLink: '(बदलें)',
    undo: 'वापस लें',
    total: 'कुल',
    itemsSuffix: 'आइटम',
    simulatedDemoCheckout: 'सिमुलेटेड डेमो चेकआउट',
    selectAddressBelow: 'नीचे से एक पता चुनें',
    placeBtn: 'डेमो ऑर्डर करें',
    addHint: 'पहले कोई आइटम जोड़ें',
    confirmBtn: 'ऑर्डर कन्फर्म करें',
    cancelBtn: 'रद्द करें',
    noReal: 'कोई असली ऑर्डर या पेमेंट नहीं होता है।',
    footerDisclaimer: 'सभी रेस्टोरेंट, डिश और कीमतें सिमुलेटेड हैं। यह असली स्विगी डेटा नहीं है।',
    tourSteps: [
      {
        target: 'language',
        title: '1. अपनी भाषा चुनें',
        body: 'English, हिन्दी या मराठी चुनें — या हिंग्लिश में स्वाभाविक रूप से बोलें, मीलमेट अपने-आप समझ जाएगा।',
      },
      {
        target: 'ai-dock',
        title: '2. AI असिस्टेंट खोलें',
        body: 'मेन्यू देखते समय कभी भी कोने वाले Ask AI बटन को दबाकर वॉइस असिस्टेंट खोलें।',
      },
      {
        target: 'mic',
        title: '3. हैंड्स-फ़्री वॉइस ऑर्ब',
        body: 'माइक को एक बार टैप करके खुला रखें। रुकने पर संदेश अपने-आप जाता है, या रोकने के लिए माइक/Stop दबाएं।',
      },
      {
        target: 'ai-settings',
        title: '4. असिस्टेंट सेटिंग्स',
        body: 'पता, स्पीच रिकॉग्नाइज़र (Browser / Local Whisper) और डेटा स्रोत बदलने के लिए गियर आइकन दबाएं।',
      },
      {
        target: 'location',
        title: '5. डिलीवरी पता और रैंकिंग',
        body: 'मेरी लोकेशन इस्तेमाल करें या Hostel, Home या Office चुनकर नज़दीकी रेस्टोरेंट देखें।',
      },
      {
        target: 'datasource',
        title: '6. सिमुलेटेड बनाम लाइव स्विगी MCP',
        body: 'पूरे शुल्क विवरण के साथ सिमुलेटेड विकल्प देखें, या लाइव खोज के लिए स्विगी OAuth कनेक्ट करें। चेकआउट सिमुलेटेड रहता है।',
      },
    ],
    dabba: {
      title: 'कैंपस डब्बा',
      orderFood: 'खाना ऑर्डर करें',
      comingSoonSwiggy: 'स्विगी पर जल्द आ रहा है — डेमो उपलब्ध',
      demoAvailable: 'डेमो उपलब्ध',
      verifiedKitchen: 'सत्यापित किचन',
      plan: {
        weekly: 'साप्ताहिक प्लान',
        monthly: 'मासिक प्लान',
        select: 'प्लान चुनें',
      },
      price: {
        allInclusive: 'ऑल-इनक्लूसिव ✓',
        whatsIncluded: 'इसमें क्या शामिल है?',
        whatsIncludedNote: 'मूल्य में शामिल, अलग से नहीं।',
      },
      credits: {
        balance: 'क्रेडिट बैलेंस',
        topUp: '+ ₹110 जोड़ें',
      },
      menu: {
        title: 'इस हफ्ते का मेनू और वोट',
        vote: 'वोट दें',
        votesSuffix: 'वोट',
      },
      squad: {
        title: 'डब्बा स्क्वाड',
        join: 'स्क्वाड जॉइन करें',
        create: 'स्क्वाड बनाएं',
        placeholder: '6-अक्षर कोड (जैसे ABC123)',
        members: 'सदस्य',
      },
      dropPoint: {
        select: 'कैंपस ड्रॉप पॉइंट चुनें',
      },
      subscription: {
        active: 'सक्रिय डब्बा सब्सक्रिप्शन',
        mealsLeft: 'मील शेष',
        pauseResume: 'पॉज़ / चालू करें',
        nextDelivery: 'ड्रॉप समय',
      },
      checkout: {
        reassurance: 'ऑल-इनक्लूसिव ✓ · कोई प्लेटफॉर्म शुल्क नहीं · कोई अतिरिक्त GST नहीं',
        confirmSubscribe: 'डेमो सब्सक्रिप्शन कन्फर्म करें',
      },
      suggestions: [
        'Weekly dabba subscribe karo',
        'Is hafte ka menu',
        'Kitne credits bache',
        'हॉस्टल गेट 2 पर ड्रॉप करो',
      ],
    },
    identity: {
      title: 'अपना मोबाइल नंबर जोड़ें',
      subtitle: 'कैंपस डब्बा क्रेडिट और सब्सक्रिप्शन किसी भी डिवाइस पर सुरक्षित रखें।',
      phoneLabel: 'मोबाइल नंबर',
      phonePlaceholder: '+91 98765 43210',
      displayNameLabel: 'नाम (वैकल्पिक)',
      demoNote: 'डेमो के लिए OTP नहीं — प्रोडक्शन में SMS कोड भेजा जाता है।',
      submit: 'कैंपस डब्बा पर जाएं',
      created: 'खाता बन गया! आपके डब्बा क्रेडिट जुड़ गए हैं।',
      welcomeBack: 'वापस स्वागत है, {name}! {n} क्रेडिट वापस मिल गए।',
      signOut: 'साइन आउट',
      signIn: 'साइन इन',
      sendOtp: 'OTP भेजें',
      otpLabel: '6 अंकों का OTP दर्ज करें',
      otpPlaceholder: '6-अंक कोड',
      verifyOtp: 'सत्यापित करें और साइन इन करें',
      resendOtp: 'OTP फिर भेजें',
      changeNumber: 'नंबर बदलें',
      demoOtpHint: 'डेमो OTP (SMS कुंजी नहीं): {otp}',
    },
    menuStore: {
      pickedForYou: 'आपके लिए खास',
      browseMenu: 'Swiggy मेनू (सिमुलेटेड)',
      searchPlaceholder: 'डिश, रेस्टोरेंट या व्यंजन खोजें...',
      allCuisines: 'सभी व्यंजन',
      allDiets: 'सभी',
      vegOnlyFilter: 'वेज',
      nonVegFilter: 'नॉन-वेज',
      allBudgets: 'कोई भी कीमत',
      under150: '₹150 से कम',
      under200: '₹200 से कम',
      under300: '₹300 से कम',
      addBtn: '+ जोड़ें',
      emptyFilter: 'इन फ़िल्टर से कोई डिश नहीं मिली। फ़िल्टर हटाकर देखें।',
      replacePrompt: 'कार्ट में {current} के आइटम हैं। क्या {next} से {item} बदलें?',
      replaceConfirm: 'कार्ट बदलें',
      replaceCancel: 'पुराना रखें',
      tastePrefsLabel: 'तीखापन',
      spiceAny: 'कोई भी',
      spiceMild: 'हल्का',
      spiceMedium: 'मध्यम',
      spiceHot: 'तीखा',
      jainTag: 'जैन',
      proteinSuffix: 'g प्रोटीन',
    },
    aiBubble: {
      askAi: 'AI से पूछें',
      openAssistant: 'AI सहायक खोलें',
      dockCorner: 'छोटा करें',
      flowToggleLabel: 'AI एक्शन फ़्लो',
      flowOn: 'फ़्लो दिखाएं',
      flowOff: 'सीधे जोड़ें',
      flowOnHint: 'AI को स्क्रीन पर क्लिक करते देखें',
      flowOffHint: 'तुरंत सीधा अपडेट',
      dockedDone: 'काम पूरा हुआ',
    },
  },
  'mr-IN': {
    welcome: 'तुम्हाला काय खायचे आहे?',
    offlineMode: 'की सेट नाही · ऑफलाइन मोड',
    aiModePrefix: 'AI मोड',
    backendDisconnected: 'बॅकएंड कनेक्ट नाही',
    muteVoice: 'सहायक आवाज म्यूट करा',
    unmuteVoice: 'सहायक आवाज चालू करा',
    normalSpeed: 'सामान्य बोलण्याचा वेग',
    slowerSpeed: 'हळू बोलण्याचा वेग',
    newSession: 'नवीन सत्र सुरू करा',
    tourAria: 'हे कसे काम करते टूर',
    tour: 'टूर',
    backToMealmate: 'मीलमेटवर परत जा',
    eyebrow: 'तुमचा फूड असिस्टंट',
    headline: 'तुम्हाला काय खायचे आहे ते सांगा.',
    speakingMicOpen: 'बोलत आहे... (थांबवण्यासाठी माइक दाबा किंवा मोठ्याने बोला)',
    speakingTapToInterrupt: 'बोलत आहे... (थांबवण्यासाठी माइक दाबा किंवा मोठ्याने बोला)',
    thinking: 'विचार करत आहे...',
    listeningHandsFree: 'हँड्स-फ्री माइक चालू — सहज बोला',
    listening: 'ऐकत आहे...',
    stop: 'थांबवा',
    outdatedOptions: 'जुने पर्याय',
    turnOffHandsFree: 'ऑलवेज-ओपन व्हॉइस मोड बंद करा',
    speechLangAria: 'बोलण्याची ओळख भाषा',
    placeholder: 'तुमची ऑर्डर टाइप करा...',
    foodRequestAria: 'जेवणाची विनंती',
    send: 'पाठवा',
    hearingPrefix: 'ऐकू आले',
    micHandsFreeHint: 'हँड्स-फ्री माइक चालू — बोला (थांबल्यावर आपोआप पाठवले जाईल)',
    micListeningHint: 'ऐकत आहे... बोला (थांबल्यावर आपोआप पाठवले जाईल)',
    handsFreeOpen: 'हँड्स-फ्री माइक चालू',
    suggestionChipsAria: 'नमुना सूचना',
    suggestionChips: [
      'मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे',
      '१५० रुपयांच्या आत पनीर हवे आहे',
      'मला मसाला डोसा हवा आहे',
      'कार्टमध्ये दोन बिर्याणी जोडा',
    ],
    locating: 'लोकेशन शोधत आहे...',
    locationActive: 'लोकेशन सक्रिय',
    useMyLocation: 'माझे लोकेशन वापरा',
    closeAddresses: 'पत्ते बंद करा',
    addAddressesBtn: '+ माझे पत्ते',
    myAddressesTitle: 'माझे पत्ते (फक्त याच डिव्हाइसवर जतन)',
    labelPlaceholder: 'लेबल (उदा. Hostel)',
    notePlaceholder: 'रस्ता/खोलीची टीप (ऐच्छिक)',
    save: 'जतन करा',
    prefsLabel: 'आवड:',
    vegOnly: 'फक्त व्हेज',
    jain: 'जैन',
    noOnionGarlic: 'कांदा-लसूण विरहित',
    dataSource: 'डेटा स्रोत:',
    simulated: 'सिमुलेटेड',
    liveSwiggyMcp: 'लाइव्ह स्विगी MCP',
    swiggyConnected: 'स्विगी कनेक्टेड',
    disconnect: 'डिस्कनेक्ट',
    connectSwiggy: 'स्विगी कनेक्ट करा (OAuth)',
    liveCheckoutNote: 'फक्त शोध आणि कार्ट पाहण्यासाठी — चेकआउट सिमुलेटेड राहील.',
    demoOutage: 'डेमो आउटेज:',
    swiggyDown: 'स्विगी बंद',
    swiggyUp: 'स्विगी चालू',
    demoOrderPlaced: 'डेमो ऑर्डर झाली',
    orderLabel: 'ऑर्डर',
    noRealOrderNote: 'कोणतीही खरी ऑर्डर किंवा पेमेंट होत नाही. फक्त सिमुलेटेड पुष्टी.',
    swiggyOptionsTitle: 'स्विगी पर्याय (सिमुलेटेड)',
    foundSuffix: 'सापडले',
    cheapest: 'सर्वात स्वस्त',
    simulatedTag: 'सिमुलेटेड',
    minUnit: 'मिनिटे',
    kmAway: 'किमी दूर',
    breakdown: 'खर्चाचा तपशील',
    foodLabel: 'जेवण',
    delivery: 'डिलिव्हरी',
    platformFee: 'प्लॅटफॉर्म शुल्क',
    packaging: 'पॅकेजिंग',
    taxGst: 'कर (GST)',
    discount: 'सवलत',
    selectOption: 'पर्याय निवडा',
    simulatedResultsTitle: 'सिमुलेटेड स्विगी परिणाम',
    simulatedResultsHint:
      'अंतिम किमतींसह रँक केलेले स्विगी पर्याय पाहण्यासाठी डिश (आणि Hostel किंवा Home सारखा डिलिव्हरी पत्ता) विचारा.',
    replaceCartPrompt: 'सध्याच्या कार्टऐवजी नवीन रेस्टॉरंटचे आयटम ठेवायचे का?',
    confirmAddressPrompt: 'डिलिव्हरीचा पत्ता नक्की करायचा का?',
    yes: 'होय',
    keep: 'ठेवा',
    change: 'बदला',
    yourCart: 'तुमचे कार्ट',
    deliveringTo: 'डिलिव्हरी पत्ता:',
    changeLink: '(बदला)',
    undo: 'मागे घ्या',
    total: 'एकूण',
    itemsSuffix: 'आयटम',
    simulatedDemoCheckout: 'सिमुलेटेड डेमो चेकआउट',
    selectAddressBelow: 'खालीलपैकी एक पत्ता निवडा',
    placeBtn: 'डेमो ऑर्डर करा',
    addHint: 'आधी एखादा आयटम जोडा',
    confirmBtn: 'ऑर्डर कन्फर्म करा',
    cancelBtn: 'रद्द करा',
    noReal: 'कोणतीही खरी ऑर्डर किंवा पेमेंट होत नाही.',
    footerDisclaimer: 'सर्व रेस्टॉरंट, डिश आणि किमती सिमुलेटेड आहेत. हा खरा स्विगी डेटा नाही.',
    tourSteps: [
      {
        target: 'language',
        title: '1. तुमची भाषा निवडा',
        body: 'English, हिन्दी किंवा मराठी निवडा — किंवा सहज बोला, मीलमेट भाषा आपोआप ओळखते.',
      },
      {
        target: 'ai-dock',
        title: '2. AI असिस्टंट उघडा',
        body: 'मेनू पाहताना कधीही कोपऱ्यातील Ask AI बटण दाबून व्हॉइस असिस्टंट उघडा.',
      },
      {
        target: 'mic',
        title: '3. हँड्स-फ्री व्हॉइस ऑर्ब',
        body: 'माइक एकदा दाबून चालू ठेवा. बोलून थांबल्यावर संदेश आपोआप जातो, किंवा थांबवण्यासाठी माइक/Stop दाबा.',
      },
      {
        target: 'ai-settings',
        title: '4. असिस्टंट सेटिंग्स',
        body: 'पत्ता, स्पीच रिकॉग्नायझर (Browser / Local Whisper) आणि डेटा स्रोत बदलण्यासाठी गिअर आयकॉन दाबा.',
      },
      {
        target: 'location',
        title: '5. डिलिव्हरी पत्ता आणि रँकिंग',
        body: 'माझे लोकेशन वापरा किंवा Hostel, Home किंवा Office निवडून जवळचे पर्याय पहा.',
      },
      {
        target: 'datasource',
        title: '6. सिमुलेटेड आणि लाइव्ह स्विगी MCP',
        body: 'पूर्ण शुल्कासह सिमुलेटेड पर्याय पहा, किंवा लाइव्ह शोधासाठी स्विगी OAuth कनेक्ट करा. चेकआउट सिमुलेटेड राहतो.',
      },
    ],
    dabba: {
      title: 'कॅम्पस डबा',
      orderFood: 'जेवण ऑर्डर करा',
      comingSoonSwiggy: 'स्विगीवर लवकरच येत आहे — डेमो उपलब्ध',
      demoAvailable: 'डेमो उपलब्ध',
      verifiedKitchen: 'प्रमाणित किचन',
      plan: {
        weekly: 'साप्ताहिक प्लॅन',
        monthly: 'मासिक प्लॅन',
        select: 'प्लॅन निवडा',
      },
      price: {
        allInclusive: 'ऑल-इनक्लुझिव्ह ✓',
        whatsIncluded: 'यामध्ये काय समाविष्ट आहे?',
        whatsIncludedNote: 'किमतीत समाविष्ट, वेगळे शुल्क नाही.',
      },
      credits: {
        balance: 'क्रेडिट बॅलन्स',
        topUp: '+ ₹110 जोडा',
      },
      menu: {
        title: 'या आठवड्याचा मेनू आणि मते',
        vote: 'मत द्या',
        votesSuffix: 'मते',
      },
      squad: {
        title: 'डबा स्क्वाड',
        join: 'स्क्वाड जॉईन करा',
        create: 'स्क्वाड तयार करा',
        placeholder: '6-अक्षरी कोड (उदा. ABC123)',
        members: 'सदस्य',
      },
      dropPoint: {
        select: 'कॅम्पस ड्रॉप पॉईंट निवडा',
      },
      subscription: {
        active: 'सक्रिय डबा सबस्क्रिप्शन',
        mealsLeft: 'जेवण शिल्लक',
        pauseResume: 'थांबवा / सुरू करा',
        nextDelivery: 'ड्रॉप वेळ',
      },
      checkout: {
        reassurance: 'ऑल-इनक्लुझिव्ह ✓ · कोणतेही प्लॅटफॉर्म शुल्क नाही · अतिरिक्त GST नाही',
        confirmSubscribe: 'डेमो सबस्क्रिप्शन कन्फर्म करा',
      },
      suggestions: [
        'मला साप्ताहिक डबा हवा आहे',
        'या आठवड्याचा मेनू दाखवा',
        'किती क्रेडिट शिल्लक आहेत',
        'हॉस्टेल गेट २ वर टाका',
      ],
    },
    identity: {
      title: 'तुमचा मोबाईल नंबर जोडा',
      subtitle: 'तुमचे कॅम्पस डबा क्रेडिट आणि सबस्क्रिप्शन कोणत्याही डिव्हाइसवर ठेवा.',
      phoneLabel: 'मोबाईल नंबर',
      phonePlaceholder: '+91 98765 43210',
      displayNameLabel: 'नाव (पर्यायी)',
      demoNote: 'डेमोसाठी OTP नाही — प्रत्यक्ष वापरात SMS कोड पाठवला जातो.',
      submit: 'कॅम्पस डबा सुरू करा',
      created: 'खाते तयार झाले! तुमचे डबा क्रेडिट जोडले आहेत.',
      welcomeBack: 'पुन्हा स्वागत आहे, {name}! {n} क्रेडिट परत मिळाले.',
      signOut: 'साइन आउट',
      signIn: 'साइन इन',
      sendOtp: 'OTP पाठवा',
      otpLabel: '6 अंकी OTP टाका',
      otpPlaceholder: '6-अंकी कोड',
      verifyOtp: 'पडताळा आणि साइन इन करा',
      resendOtp: 'OTP पुन्हा पाठवा',
      changeNumber: 'नंबर बदला',
      demoOtpHint: 'डेमो OTP (SMS की नाही): {otp}',
    },
    menuStore: {
      pickedForYou: 'तुमच्यासाठी खास',
      browseMenu: 'Swiggy मेनू (सिम्युलेटेड)',
      searchPlaceholder: 'डिश, रेस्टॉरंट किंवा प्रकार शोधा...',
      allCuisines: 'सर्व प्रकार',
      allDiets: 'सर्व',
      vegOnlyFilter: 'व्हेज',
      nonVegFilter: 'नॉन-व्हेज',
      allBudgets: 'कोणतीही किंमत',
      under150: '₹150 पेक्षा कमी',
      under200: '₹200 पेक्षा कमी',
      under300: '₹300 पेक्षा कमी',
      addBtn: '+ जोडा',
      emptyFilter: 'या फिल्टरनुसार कोणतीही डिश सापडली नाही.',
      replacePrompt: 'कार्टमध्ये {current} चे आयटम आहेत. {next} मधून {item} बदलायचे का?',
      replaceConfirm: 'कार्ट बदला',
      replaceCancel: 'सध्याचे ठेवा',
      tastePrefsLabel: 'तिखटपणा',
      spiceAny: 'कोणतेही',
      spiceMild: 'कमी तिखट',
      spiceMedium: 'मध्यम',
      spiceHot: 'तिखट',
      jainTag: 'जैन',
      proteinSuffix: 'g प्रथिने',
    },
    aiBubble: {
      askAi: 'AI ला विचारा',
      openAssistant: 'AI सहाय्यक उघडा',
      dockCorner: 'लहान करा',
      flowToggleLabel: 'AI अॅक्शन फ्लो',
      flowOn: 'फ्लो दाखवा',
      flowOff: 'थेट जोडा',
      flowOnHint: 'AI स्क्रीनवर क्लिक करताना पहा',
      flowOffHint: 'त्वरित थेट अपडेट',
      dockedDone: 'कृती पूर्ण झाली',
    },
  },
};
