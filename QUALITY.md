# Quality scorecard

Quality scorecard for every built app.

Automated checks (measured from the code, 60 points):
  tests     15  at least 4 test cases            (minimum to pass: 3)
  asserts   10  at least 8 assertions            (minimum: 5)
  errors    10  a test proves bad input is refused (minimum: 1 such test)
  validate  10  the logic rejects bad input with a friendly message
  depth     10  at least 3 inputs and 3 result lines or a table
  docs       5  README with what the app does

Review (scored by a reviewer against the app's purpose, 40 points), from quality/reviews/*.json:
  useful    10  solves a real everyday need, not filler
  complete  10  the core job is fully done, not a stub
  correct   10  results checked against a known answer or reference
  edges     10  sensible on empty, zero, huge, odd and wrong inputs

An app passes when it meets every automated minimum, has a review, and scores at least 70.

**1000 of 1000 built apps pass. Average score 93.5/100.**

Regenerate with `python quality/score.py`. CI runs `python quality/score.py --check`.

| App | Platform | Score | Result |
|---|---|---|---|
| 99 Names of Allah | android | 92 | pass |
| Age Calculator (mobile) | android | 93 | pass |
| Allergy Card | android | 93 | pass |
| Altimeter | android | 91 | pass |
| Appointments Book | android | 93 | pass |
| Area Measure (Marla) | android | 96 | pass |
| Attendance Calculator (mobile) | android | 95 | pass |
| Azkar Counter | android | 93 | pass |
| BMI & Body Tracker | android | 94 | pass |
| Baby Care Log | android | 93 | pass |
| Baby Growth Tracker | android | 92 | pass |
| Battery Info | android | 91 | pass |
| Bill Reminders | android | 92 | pass |
| Birthday Reminder | android | 92 | pass |
| Blood Pressure Diary | android | 90 | pass |
| Blood Sugar Diary | android | 92 | pass |
| Body Measurements Log | android | 91 | pass |
| Breathing Coach | android | 93 | pass |
| Budget Planner | android | 96 | pass |
| CGPA Calculator (mobile) | android | 97 | pass |
| Calculator with History | android | 93 | pass |
| Calorie Tracker | android | 94 | pass |
| Calories Burned Estimator | android | 94 | pass |
| Car Maintenance Log | android | 94 | pass |
| Cash Counter | android | 93 | pass |
| Checklists | android | 92 | pass |
| Chemistry Molar Mass | android | 96 | pass |
| Chore Rotation | android | 93 | pass |
| Class Timetable | android | 93 | pass |
| Clipboard Notes | android | 92 | pass |
| Committee (BC) Tracker | android | 96 | pass |
| Compass | android | 93 | pass |
| Contact Follow-up | android | 92 | pass |
| Counter (Tally) | android | 93 | pass |
| Credit Card Due Tracker | android | 93 | pass |
| Currency Converter (mobile) | android | 95 | pass |
| Currency Quick Convert | android | 94 | pass |
| Customer List | android | 92 | pass |
| Daily Affirmations | android | 92 | pass |
| Daily Cash Book | android | 96 | pass |
| Daily Gratitude | android | 92 | pass |
| Daily Planner | android | 92 | pass |
| Daily Quote Widget | android | 90 | pass |
| Daily Sales Book | android | 97 | pass |
| Date Calculator | android | 95 | pass |
| Debt Payoff Planner | android | 97 | pass |
| Decision Maker | android | 90 | pass |
| Delivery Tracker | android | 94 | pass |
| Device Info | android | 92 | pass |
| Digital Detox Timer | android | 92 | pass |
| Discount Calculator (mobile) | android | 96 | pass |
| Do Not Disturb Scheduler | android | 93 | pass |
| Doctor Visit Notes | android | 93 | pass |
| Document Scanner | android | 94 | pass |
| Donation Tracker | android | 96 | pass |
| Electricity Bill Calculator (PK) | android | 91 | pass |
| Emergency SOS | android | 94 | pass |
| English to Urdu Dictionary (offline) | android | 92 | pass |
| Equation Solver (mobile) | android | 94 | pass |
| Event Countdown | android | 93 | pass |
| Exam Countdown | android | 94 | pass |
| Expense Book | android | 93 | pass |
| Expense Tracker | android | 95 | pass |
| Eye Exercise Reminder | android | 91 | pass |
| Family Calendar | android | 93 | pass |
| Family Contacts Card | android | 93 | pass |
| Family Shopping List | android | 93 | pass |
| Fasting Days Tracker | android | 94 | pass |
| Fasting Tracker | android | 92 | pass |
| Field Visit Log | android | 92 | pass |
| First Aid Guide (offline) | android | 92 | pass |
| Flashcards (mobile) | android | 94 | pass |
| Flashlight with SOS | android | 93 | pass |
| Flight Countdown | android | 94 | pass |
| Formula Book | android | 92 | pass |
| Fraction Calculator (mobile) | android | 95 | pass |
| Fuel Expense Log | android | 93 | pass |
| Fuel Stops Planner | android | 94 | pass |
| GPA Calculator (mobile) | android | 95 | pass |
| Gas Cylinder Tracker | android | 95 | pass |
| Gift Planner | android | 90 | pass |
| Goal Tracker | android | 92 | pass |
| Gold Rate Calculator | android | 95 | pass |
| Grocery Budget | android | 94 | pass |
| Guitar Tuner | android | 94 | pass |
| HIIT Interval Timer | android | 91 | pass |
| Habit Breaker | android | 93 | pass |
| Habit Tracker | android | 93 | pass |
| Hadith of the Day | android | 92 | pass |
| Hajj & Umrah Guide | android | 91 | pass |
| Health Records Vault | android | 93 | pass |
| Heart Rate Zones | android | 94 | pass |
| Hijri Calendar | android | 93 | pass |
| Home Inventory (mobile) | android | 93 | pass |
| Home Maintenance | android | 93 | pass |
| Homework Tracker | android | 93 | pass |
| Hotel Booking Notes | android | 93 | pass |
| Hours Worked Log | android | 94 | pass |
| Hydration for Ramadan | android | 94 | pass |
| Income Tax Calculator (PK) | android | 94 | pass |
| Inventory (mobile) | android | 93 | pass |
| Invoice Maker (mobile) | android | 93 | pass |
| Islamic Duas Collection | android | 92 | pass |
| Islamic Inheritance (mobile) | android | 92 | pass |
| Journal | android | 91 | pass |
| Kids ABC | android | 93 | pass |
| Kids Counting | android | 92 | pass |
| Kids Pocket Money | android | 93 | pass |
| Kids Reward Stars | android | 92 | pass |
| Kindness Challenge | android | 92 | pass |
| Laundry Tracker | android | 93 | pass |
| Learn Arabic Letters | android | 93 | pass |
| Life Goals Board | android | 92 | pass |
| Load Shedding Schedule | android | 94 | pass |
| Loan EMI Calculator (mobile) | android | 98 | pass |
| Luggage Weight Check | android | 93 | pass |
| Magnifier | android | 93 | pass |
| Maid Attendance | android | 95 | pass |
| Math Quiz | android | 93 | pass |
| Meal Planner (mobile) | android | 92 | pass |
| Medicine Reminder | android | 94 | pass |
| Meditation Timer | android | 93 | pass |
| Meeting Notes | android | 93 | pass |
| Metronome | android | 92 | pass |
| Milk Delivery Log | android | 95 | pass |
| Mood Diary | android | 92 | pass |
| Morse Flashlight | android | 92 | pass |
| Multiplication Tables | android | 94 | pass |
| Namaz Tracker | android | 94 | pass |
| Net Worth Tracker | android | 94 | pass |
| Newspaper Bill Log | android | 94 | pass |
| Night Light | android | 91 | pass |
| Notes | android | 94 | pass |
| Offline Notes for Trips | android | 92 | pass |
| Order Book | android | 94 | pass |
| PDF Viewer (lite) | android | 93 | pass |
| Packing Checklist | android | 93 | pass |
| Packing List | android | 91 | pass |
| Parking Spot Saver | android | 91 | pass |
| Parking Timer | android | 91 | pass |
| Party Planner | android | 93 | pass |
| Password-free Bookmarks | android | 93 | pass |
| Percentage Calculator (mobile) | android | 96 | pass |
| Period & Cycle Tracker | android | 95 | pass |
| Periodic Table (mobile) | android | 94 | pass |
| Pet Care | android | 93 | pass |
| Petrol Cost Splitter | android | 95 | pass |
| Phrasebook | android | 92 | pass |
| Physics Solver | android | 93 | pass |
| Pill Count Tracker | android | 95 | pass |
| Places Visited Log | android | 92 | pass |
| Plank Timer | android | 92 | pass |
| Plant Care | android | 92 | pass |
| Pomodoro Focus | android | 93 | pass |
| Posture Reminder (mobile) | android | 92 | pass |
| Prayer Times | android | 94 | pass |
| Pregnancy Week Tracker | android | 95 | pass |
| Price List | android | 93 | pass |
| Profit Calculator | android | 96 | pass |
| Profit Margin (mobile) | android | 93 | pass |
| Pros and Cons | android | 92 | pass |
| Protractor | android | 92 | pass |
| Push-up Counter | android | 92 | pass |
| QR & Barcode Scanner | android | 94 | pass |
| QR Code Maker | android | 93 | pass |
| Qibla Finder | android | 93 | pass |
| Quick Contacts Dial | android | 91 | pass |
| Quiz Maker (mobile) | android | 92 | pass |
| Quotation Maker (mobile) | android | 92 | pass |
| Quotes Collection | android | 92 | pass |
| Quran Recitation Tracker | android | 94 | pass |
| Ramadan Timetable | android | 94 | pass |
| Random Number & Dice | android | 92 | pass |
| Reading Tracker | android | 94 | pass |
| Receipt Maker | android | 94 | pass |
| Receipts Keeper | android | 91 | pass |
| Recipe Book | android | 92 | pass |
| Recurring Deposit Calculator | android | 92 | pass |
| Reminder by Location | android | 92 | pass |
| Rent Tracker | android | 93 | pass |
| Rental Tracker | android | 92 | pass |
| Road Trip Splitter | android | 93 | pass |
| Ruler | android | 92 | pass |
| Running Pace Calculator | android | 93 | pass |
| Sadaqah Tracker | android | 93 | pass |
| Salary Book | android | 95 | pass |
| Salary Calculator | android | 93 | pass |
| Sales Counter | android | 93 | pass |
| Savings Goals | android | 91 | pass |
| School Fee Tracker | android | 94 | pass |
| Science Facts | android | 92 | pass |
| Screen Ruler for Plots | android | 91 | pass |
| Screen Time Notes | android | 92 | pass |
| Service Job Tracker | android | 93 | pass |
| Shift Calendar | android | 93 | pass |
| Shop Khata | android | 95 | pass |
| Shopping List | android | 94 | pass |
| Shopping Price Compare | android | 93 | pass |
| Simple Calendar Notes | android | 93 | pass |
| Sleep Timer & Log | android | 92 | pass |
| Sound Meter | android | 93 | pass |
| Speedometer (GPS) | android | 93 | pass |
| Spelling Bee | android | 93 | pass |
| Spirit Level | android | 93 | pass |
| Split Bills | android | 92 | pass |
| Squat Challenge | android | 92 | pass |
| Staff Attendance | android | 94 | pass |
| Statistics Calculator (mobile) | android | 95 | pass |
| Step Counter | android | 90 | pass |
| Stock Portfolio Notes | android | 93 | pass |
| Stopwatch & Lap Timer | android | 91 | pass |
| Storage Cleaner Guide | android | 91 | pass |
| Study Pomodoro | android | 93 | pass |
| Study Timer | android | 92 | pass |
| Subscription Tracker | android | 94 | pass |
| Supplier Payments | android | 93 | pass |
| Symptom Tracker | android | 93 | pass |
| Tailor Measurements | android | 93 | pass |
| Tasbeeh Counter | android | 94 | pass |
| Tenant Manager | android | 94 | pass |
| Text Scanner (OCR) | android | 90 | pass |
| Time Tracker | android | 94 | pass |
| Time Zone Helper | android | 95 | pass |
| Timer Presets | android | 92 | pass |
| Tip & Split Calculator | android | 93 | pass |
| Tip Calculator (mobile) | android | 92 | pass |
| To-Do & Tasks | android | 92 | pass |
| Travel Documents Vault | android | 92 | pass |
| Travel Expenses | android | 93 | pass |
| Trip Planner | android | 93 | pass |
| Typing Practice | android | 91 | pass |
| Udhaar (Credit) Book | android | 96 | pass |
| Unit Circle Quiz | android | 93 | pass |
| Unit Converter | android | 96 | pass |
| Utility Meter Readings | android | 93 | pass |
| Vaccination Card | android | 93 | pass |
| Visa Checklist | android | 90 | pass |
| Vocabulary Builder (mobile) | android | 93 | pass |
| Voice Notes | android | 93 | pass |
| Wallet Balance Tracker | android | 94 | pass |
| Wardrobe Organizer | android | 92 | pass |
| Water Reminder | android | 93 | pass |
| Water Tanker Log | android | 93 | pass |
| Wedding Expense Tracker | android | 93 | pass |
| Weight Loss Goal | android | 93 | pass |
| Whiteboard | android | 90 | pass |
| Wi‑Fi QR Share | android | 93 | pass |
| Workout Log | android | 93 | pass |
| World Clock (mobile) | android | 92 | pass |
| Zakat Calculator (mobile) | android | 97 | pass |
| .gitignore Builder | web | 92 | pass |
| 2FA Backup Code Formatter | web | 92 | pass |
| API Request Builder | web | 94 | pass |
| ASCII Art Generator | web | 92 | pass |
| Acronym Generator | web | 92 | pass |
| Ad Spend ROI (ROAS) | web | 95 | pass |
| Add Days to Date | web | 96 | pass |
| Age Calculator | web | 95 | pass |
| Air Conditioner Size Calculator | web | 94 | pass |
| Alcohol-free Days Tracker | web | 93 | pass |
| Anagram Finder | web | 94 | pass |
| Angle Converter | web | 95 | pass |
| Area Converter | web | 97 | pass |
| Aspect Ratio Calculator | web | 95 | pass |
| Attendance Percentage Calculator | web | 97 | pass |
| Audio Recorder | web | 92 | pass |
| Audio Trimmer | web | 93 | pass |
| Average Calculator | web | 96 | pass |
| BMI Calculator | web | 97 | pass |
| BMR & Calorie Calculator | web | 96 | pass |
| Baby Feeding Log | web | 95 | pass |
| Baby Name Finder | web | 92 | pass |
| Barcode Generator | web | 93 | pass |
| Base64 Encoder/Decoder | web | 98 | pass |
| Big-O Cheat Sheet | web | 93 | pass |
| Bill Reminder Planner | web | 93 | pass |
| Birthday Reminder List | web | 96 | pass |
| Blood Pressure Log | web | 96 | pass |
| Blood Sugar Log | web | 96 | pass |
| Body Fat Calculator | web | 95 | pass |
| Bookmark Organizer | web | 93 | pass |
| Border Radius Previewer | web | 92 | pass |
| Box Shadow Generator | web | 93 | pass |
| Braille Translator | web | 93 | pass |
| Break-even Calculator | web | 96 | pass |
| Breathing Exercise | web | 95 | pass |
| Budget Planner 50/30/20 | web | 95 | pass |
| Bulk Text Prefix/Suffix | web | 92 | pass |
| Business Card Maker | web | 93 | pass |
| Business Model Canvas | web | 93 | pass |
| Business Name Generator | web | 93 | pass |
| Byte Size Converter | web | 94 | pass |
| CAGR Calculator | web | 96 | pass |
| CGPA Calculator | web | 97 | pass |
| CSS Button Generator | web | 93 | pass |
| CSS Gradient Generator | web | 93 | pass |
| CSV Viewer | web | 91 | pass |
| CSV to JSON Converter | web | 96 | pass |
| Calorie Counter | web | 94 | pass |
| Calories Burned Calculator | web | 94 | pass |
| Car Loan Calculator | web | 96 | pass |
| Car Service Reminder | web | 96 | pass |
| Case Converter | web | 95 | pass |
| Case Converter for Code | web | 93 | pass |
| Cash Flow Forecast | web | 95 | pass |
| Character Counter for Social | web | 92 | pass |
| Checklist Maker | web | 94 | pass |
| Child Growth Percentile | web | 93 | pass |
| Chmod Calculator | web | 96 | pass |
| Chore Chart | web | 93 | pass |
| Churn Rate Calculator | web | 94 | pass |
| Citation Generator | web | 92 | pass |
| Clothing Size Converter | web | 93 | pass |
| Coin Flipper | web | 93 | pass |
| Color Blindness Simulator | web | 93 | pass |
| Color Converter | web | 95 | pass |
| Color Palette Generator | web | 93 | pass |
| Color Picker from Image | web | 93 | pass |
| Committee (ROSCA) Planner | web | 94 | pass |
| Compound Interest Calculator | web | 96 | pass |
| Concrete Calculator | web | 96 | pass |
| Construction Material Estimator | web | 94 | pass |
| Contrast Checker | web | 97 | pass |
| Conversion Rate Calculator | web | 94 | pass |
| Cookie Banner Generator | web | 94 | pass |
| Cooking Measurement Converter | web | 94 | pass |
| Countdown Timer | web | 95 | pass |
| Cover Letter Builder | web | 94 | pass |
| Credit Card Payoff Calculator | web | 96 | pass |
| Cron Expression Explainer | web | 96 | pass |
| Crontab Generator | web | 93 | pass |
| Currency Cash Planner | web | 93 | pass |
| Currency Converter (offline rates) | web | 94 | pass |
| Currency Denomination Counter | web | 97 | pass |
| Customer Feedback Form Builder | web | 93 | pass |
| Customer Lifetime Value | web | 95 | pass |
| Customer List (Mini CRM) | web | 93 | pass |
| Daily Journal | web | 93 | pass |
| Daily Planner | web | 94 | pass |
| Data Breach Hygiene Checklist | web | 92 | pass |
| Data Size Converter | web | 94 | pass |
| Date Difference Calculator | web | 95 | pass |
| Date to Day Finder | web | 96 | pass |
| Debt Snowball Planner | web | 96 | pass |
| Decision Matrix | web | 95 | pass |
| Delivery Note Generator | web | 93 | pass |
| Depreciation Calculator | web | 94 | pass |
| Dice Roller | web | 95 | pass |
| Discount Calculator | web | 95 | pass |
| Distance Calculator | web | 94 | pass |
| Dividend Yield Calculator | web | 93 | pass |
| Dockerfile Linter | web | 92 | pass |
| Dosage by Weight Calculator | web | 94 | pass |
| Drawing Pad | web | 92 | pass |
| EXIF Remover | web | 92 | pass |
| EXIF Viewer | web | 93 | pass |
| Eisenhower Matrix | web | 94 | pass |
| Electricity Bill Estimator | web | 95 | pass |
| Electricity Cost of Appliance | web | 96 | pass |
| Electricity Load Planner | web | 94 | pass |
| Email Header Analyzer | web | 93 | pass |
| Email Signature Generator | web | 93 | pass |
| Email Template Builder | web | 95 | pass |
| Emergency Contacts Card | web | 94 | pass |
| Emergency Fund Calculator | web | 94 | pass |
| Emoji Picker | web | 93 | pass |
| Employee Leave Tracker | web | 93 | pass |
| Energy Converter | web | 94 | pass |
| Env File Validator | web | 93 | pass |
| Epoch Batch Converter | web | 95 | pass |
| Equation Balancer (Chemistry) | web | 95 | pass |
| Event Planner | web | 94 | pass |
| Event RSVP Counter | web | 93 | pass |
| Exam Countdown Planner | web | 95 | pass |
| Expense Category Analyzer | web | 92 | pass |
| Expense Claim Form | web | 93 | pass |
| Expense Splitter | web | 95 | pass |
| Eye Break Reminder (20-20-20) | web | 94 | pass |
| Family Expense Tracker | web | 94 | pass |
| Family Tree Builder | web | 93 | pass |
| Fasting Timer | web | 95 | pass |
| Favicon Generator | web | 94 | pass |
| File Hash Checker | web | 89 | pass |
| Find and Replace | web | 95 | pass |
| Fixed Deposit Calculator | web | 95 | pass |
| Flashcards | web | 93 | pass |
| Flight Time Calculator | web | 94 | pass |
| Focus Sound Generator | web | 92 | pass |
| Font Pairing Preview | web | 91 | pass |
| Fraction Calculator | web | 96 | pass |
| Freelance Project Estimator | web | 94 | pass |
| Freelancer Rate Calculator | web | 95 | pass |
| Frequency Converter | web | 95 | pass |
| Fuel Cost Calculator | web | 95 | pass |
| Fuel Economy Converter | web | 95 | pass |
| GPA Calculator | web | 96 | pass |
| Geometry Calculator | web | 95 | pass |
| Gift Ideas Tracker | web | 93 | pass |
| Git Commit Message Helper | web | 93 | pass |
| Goal Planner (OKR) | web | 94 | pass |
| Gold Price Calculator | web | 94 | pass |
| Grade Calculator (Weighted) | web | 96 | pass |
| Grade Curve Calculator | web | 95 | pass |
| Gradient Wallpaper Maker | web | 94 | pass |
| Gratitude Journal | web | 93 | pass |
| Grocery List | web | 93 | pass |
| Gross Margin Calculator | web | 95 | pass |
| Guest List Manager | web | 95 | pass |
| HTML Entity Encoder | web | 93 | pass |
| HTML to Markdown Converter | web | 91 | pass |
| HTTP Status Code Reference | web | 94 | pass |
| Habit Tracker | web | 93 | pass |
| Hajj & Umrah Checklist | web | 92 | pass |
| Hash Generator | web | 94 | pass |
| Hashtag Generator | web | 93 | pass |
| Headline Analyzer | web | 91 | pass |
| Heart Rate Zone Calculator | web | 95 | pass |
| Hijri Date Converter | web | 96 | pass |
| Holiday Planner | web | 93 | pass |
| Home Inventory | web | 94 | pass |
| Hotel Cost Comparator | web | 94 | pass |
| Hourly to Salary Converter | web | 95 | pass |
| Hours and Minutes Calculator | web | 96 | pass |
| Household Gas Usage Estimator | web | 94 | pass |
| IP Subnet Calculator | web | 97 | pass |
| Icon Search (open icons) | web | 92 | pass |
| Ideal Weight Calculator | web | 95 | pass |
| Image Compressor | web | 93 | pass |
| Image Cropper | web | 94 | pass |
| Image Format Converter | web | 93 | pass |
| Image Resizer | web | 94 | pass |
| Image to ASCII | web | 91 | pass |
| Image to Base64 | web | 94 | pass |
| Income Tax Estimator (Pakistan) | web | 95 | pass |
| Inflation Impact Calculator | web | 95 | pass |
| Interview Scorecard | web | 95 | pass |
| Inventory Tracker | web | 93 | pass |
| Invisible Character Detector | web | 94 | pass |
| Invoice Generator | web | 94 | pass |
| Invoice Late Fee Calculator | web | 94 | pass |
| Islamic Inheritance Calculator | web | 94 | pass |
| JSON Formatter & Validator | web | 96 | pass |
| JSON Path Tester | web | 93 | pass |
| JSON Schema Validator | web | 93 | pass |
| JSON to CSV Converter | web | 96 | pass |
| JWT Decoder | web | 95 | pass |
| Jet Lag Planner | web | 91 | pass |
| Job Description Generator | web | 94 | pass |
| Kanban Board | web | 92 | pass |
| Keycode Finder | web | 92 | pass |
| Keyword Density Checker | web | 93 | pass |
| Kids Reward Chart | web | 94 | pass |
| LCM and HCF Calculator | web | 94 | pass |
| Land Area Calculator (Marla/Kanal) | web | 97 | pass |
| Laundry Symbol Guide | web | 94 | pass |
| Lean Canvas | web | 93 | pass |
| Leap Year Checker | web | 95 | pass |
| Lease vs Loan Calculator | web | 93 | pass |
| Length Converter | web | 95 | pass |
| Letter Writer | web | 90 | pass |
| Letterhead Maker | web | 91 | pass |
| License Picker | web | 91 | pass |
| Line Numberer | web | 94 | pass |
| List Randomizer | web | 95 | pass |
| Loan Amortization for Business | web | 96 | pass |
| Loan Comparison Tool | web | 95 | pass |
| Loan EMI Calculator | web | 96 | pass |
| Lorem Ipsum Generator | web | 92 | pass |
| MIME Type Lookup | web | 91 | pass |
| Macro Calculator | web | 95 | pass |
| Maintenance Log | web | 95 | pass |
| Markdown Previewer | web | 92 | pass |
| Markdown Table Generator | web | 93 | pass |
| Marks Percentage Calculator | web | 96 | pass |
| Markup Calculator | web | 94 | pass |
| Math Practice Generator | web | 96 | pass |
| Matrix Calculator | web | 95 | pass |
| Meal Planner | web | 93 | pass |
| Medicine Schedule Planner | web | 95 | pass |
| Meeting Agenda Builder | web | 94 | pass |
| Meeting Cost Calculator | web | 95 | pass |
| Meeting Minutes Template | web | 95 | pass |
| Meme Generator | web | 94 | pass |
| Meta Tag Generator | web | 93 | pass |
| Mileage Log Calculator | web | 96 | pass |
| Mock Data Generator | web | 92 | pass |
| Mockup Frame Generator | web | 93 | pass |
| Molar Mass Calculator | web | 95 | pass |
| Mood Tracker | web | 95 | pass |
| Morse Code Translator | web | 94 | pass |
| Mortgage Affordability Calculator | web | 94 | pass |
| Moving Checklist | web | 94 | pass |
| Multiplication Table Generator | web | 94 | pass |
| Name Picker | web | 93 | pass |
| Net Worth Calculator | web | 94 | pass |
| Notes Pad | web | 94 | pass |
| Number Base Converter | web | 96 | pass |
| Number to Urdu Words | web | 93 | pass |
| Number to Words | web | 96 | pass |
| Ohm's Law Calculator | web | 96 | pass |
| One Rep Max Calculator | web | 94 | pass |
| Ovulation Calculator | web | 94 | pass |
| PPI Calculator | web | 95 | pass |
| Pace Calculator | web | 96 | pass |
| Packing List Generator | web | 93 | pass |
| Paint Calculator | web | 96 | pass |
| Palindrome Checker | web | 94 | pass |
| Paragraph Counter | web | 94 | pass |
| Passphrase Generator | web | 94 | pass |
| Password Generator | web | 96 | pass |
| Password Hash Strength Checker | web | 92 | pass |
| Password Strength Meter | web | 91 | pass |
| Password-free Quick Links | web | 93 | pass |
| Pay Raise Calculator | web | 95 | pass |
| Payroll Calculator | web | 93 | pass |
| Percentage Calculator | web | 94 | pass |
| Percentage Change Calculator | web | 97 | pass |
| Percentage to CGPA Converter | web | 94 | pass |
| Period Tracker | web | 96 | pass |
| Periodic Table | web | 96 | pass |
| Pet Care Tracker | web | 94 | pass |
| Petty Cash Book | web | 93 | pass |
| Phishing Link Checker | web | 93 | pass |
| Photo Collage Maker | web | 94 | pass |
| Physics Formula Solver | web | 94 | pass |
| Pixel Art Editor | web | 94 | pass |
| Placeholder Image Generator | web | 94 | pass |
| Plain Text Table Formatter | web | 91 | pass |
| Plant Watering Schedule | web | 93 | pass |
| Pocket Money Planner | web | 93 | pass |
| Pomodoro Timer | web | 93 | pass |
| Port Number Reference | web | 90 | pass |
| Posture Reminder | web | 93 | pass |
| Power Converter | web | 96 | pass |
| Pregnancy Due Date Calculator | web | 95 | pass |
| Prepayment Savings Calculator | web | 95 | pass |
| Pressure Converter | web | 93 | pass |
| Price List Maker | web | 93 | pass |
| Price per Unit Comparator | web | 96 | pass |
| Pricing Calculator | web | 96 | pass |
| Prime Number Checker | web | 94 | pass |
| Privacy Policy Generator | web | 92 | pass |
| Probability Calculator | web | 96 | pass |
| Profile Picture Cropper | web | 93 | pass |
| Profit Margin Calculator | web | 95 | pass |
| Profit and Loss Statement | web | 93 | pass |
| Pros and Cons List | web | 93 | pass |
| Protein Intake Calculator | web | 94 | pass |
| Purchase Order Generator | web | 93 | pass |
| Pythagoras Calculator | web | 96 | pass |
| QR Code Generator | web | 95 | pass |
| QR Code Reader | web | 94 | pass |
| Quadratic Equation Solver | web | 94 | pass |
| Query String Parser | web | 95 | pass |
| Quiz Maker | web | 94 | pass |
| Quotation Maker | web | 93 | pass |
| ROI Calculator | web | 95 | pass |
| ROT13 / Caesar Cipher | web | 94 | pass |
| Ramadan Hydration Planner | web | 95 | pass |
| Random Number Generator | web | 95 | pass |
| Random PIN Generator | web | 93 | pass |
| Ratio Calculator | web | 96 | pass |
| Readability Score | web | 90 | pass |
| Reading List Tracker | web | 93 | pass |
| Receipt Generator | web | 93 | pass |
| Recipe Box | web | 93 | pass |
| Recipe Scaler | web | 95 | pass |
| Recurring Task Planner | web | 95 | pass |
| Regex Tester | web | 94 | pass |
| Remove Duplicate Lines | web | 96 | pass |
| Rent Receipt Generator | web | 95 | pass |
| Rent vs Buy Comparator | web | 94 | pass |
| Resistor Color Code | web | 96 | pass |
| Responsive Breakpoint Tester | web | 93 | pass |
| Restaurant Menu Maker | web | 94 | pass |
| Resume Builder | web | 95 | pass |
| Retirement Corpus Planner | web | 95 | pass |
| Road Trip Fuel Splitter | web | 96 | pass |
| Robots.txt Generator | web | 93 | pass |
| Roman Numeral Converter | web | 96 | pass |
| Roman Urdu to Urdu Helper | web | 92 | pass |
| Rule of 72 Calculator | web | 92 | pass |
| SIP Investment Planner | web | 94 | pass |
| SQL Formatter | web | 91 | pass |
| SVG Optimizer | web | 93 | pass |
| SVG to PNG Converter | web | 94 | pass |
| SWOT Analysis Builder | web | 93 | pass |
| Salary Breakdown Calculator | web | 95 | pass |
| Salary Slip Generator | web | 94 | pass |
| Sales Commission Calculator | web | 95 | pass |
| Sales Tax / GST Calculator | web | 95 | pass |
| Savings Goal Tracker | web | 94 | pass |
| School Fee Planner | web | 94 | pass |
| Scientific Calculator | web | 94 | pass |
| Scientific Notation Converter | web | 95 | pass |
| Screen Recorder (browser) | web | 90 | pass |
| Screen Size Calculator | web | 96 | pass |
| Secret Gift Exchange | web | 95 | pass |
| Secure Note Shredder | web | 93 | pass |
| Semantic Version Comparator | web | 96 | pass |
| Sentence Splitter | web | 91 | pass |
| Shift Schedule Planner | web | 94 | pass |
| Shipping Cost Calculator | web | 93 | pass |
| Shoe Size Converter | web | 93 | pass |
| Signature Pad | web | 93 | pass |
| Significant Figures Calculator | web | 96 | pass |
| Simple Calendar | web | 93 | pass |
| Simple Interest Calculator | web | 95 | pass |
| Sitemap XML Generator | web | 93 | pass |
| Sleep Calculator | web | 94 | pass |
| Sleep Debt Calculator | web | 95 | pass |
| Slug Generator | web | 94 | pass |
| Snippet Manager | web | 93 | pass |
| Social Media Image Sizes | web | 92 | pass |
| Solar Panel Calculator | web | 95 | pass |
| Sort Lines | web | 93 | pass |
| Speech Timer Estimator | web | 95 | pass |
| Speed Converter | web | 93 | pass |
| Speed Distance Time | web | 96 | pass |
| Spelling Practice | web | 91 | pass |
| Startup Cost Calculator | web | 93 | pass |
| Statistics Calculator | web | 95 | pass |
| Steps to Distance Converter | web | 95 | pass |
| Stock Average Calculator | web | 97 | pass |
| Stopwatch with Laps | web | 87 | pass |
| Story Prompt Generator | web | 93 | pass |
| Stretching Routine Timer | web | 95 | pass |
| String Length Counter | web | 96 | pass |
| Study Timetable Maker | web | 94 | pass |
| Subscription Cost Auditor | web | 93 | pass |
| Symptom Diary | web | 94 | pass |
| Table Booking Sheet | web | 94 | pass |
| Table to Markdown | web | 93 | pass |
| Temperature Converter | web | 94 | pass |
| Tenant Rent Tracker | web | 96 | pass |
| Terms of Service Generator | web | 91 | pass |
| Text Cleaner | web | 93 | pass |
| Text Diff Checker | web | 94 | pass |
| Text Encryptor (AES) | web | 94 | pass |
| Text Escape Tool | web | 94 | pass |
| Text Reverser | web | 93 | pass |
| Text Statistics Report | web | 93 | pass |
| Text Summarizer (extractive) | web | 92 | pass |
| Text to Columns Splitter | web | 92 | pass |
| Text to Speech Reader | web | 92 | pass |
| Thumbnail Maker | web | 89 | pass |
| Tile Calculator | web | 94 | pass |
| Time Converter | web | 93 | pass |
| Time Duration Calculator | web | 96 | pass |
| Time Tracker | web | 94 | pass |
| Time Zone Converter | web | 95 | pass |
| Time Zone Meeting Planner | web | 95 | pass |
| Times Table Quiz | web | 94 | pass |
| Timesheet Calculator | web | 97 | pass |
| Tip Calculator | web | 95 | pass |
| To-Do List | web | 94 | pass |
| Travel Itinerary Builder | web | 93 | pass |
| Travel Packing Weight | web | 94 | pass |
| Travel Phrasebook | web | 92 | pass |
| Trip Budget Planner | web | 96 | pass |
| Trip Expense Log | web | 94 | pass |
| Tuition Fee Tracker | web | 94 | pass |
| Typing Speed Test | web | 93 | pass |
| Typing Tutor | web | 94 | pass |
| UPS Backup Calculator | web | 94 | pass |
| URL Encoder/Decoder | web | 95 | pass |
| UUID Generator | web | 95 | pass |
| Unicode Inspector | web | 93 | pass |
| Unit Circle Reference | web | 94 | pass |
| Unit Economics Calculator | web | 95 | pass |
| Unix Timestamp Converter | web | 96 | pass |
| Utility Meter Log | web | 94 | pass |
| Vaccination Schedule (Child) | web | 94 | pass |
| Video Frame Grabber | web | 91 | pass |
| Video to GIF | web | 92 | pass |
| Visa Document Checklist | web | 91 | pass |
| Vocabulary Builder | web | 93 | pass |
| Volume Calculator | web | 96 | pass |
| Volume Converter | web | 96 | pass |
| Volumetric Weight Calculator | web | 93 | pass |
| Waist-to-Hip Ratio | web | 95 | pass |
| Water Intake Calculator | web | 91 | pass |
| Water Tank Capacity | web | 97 | pass |
| Water Usage Calculator | web | 94 | pass |
| Watermark Adder | web | 92 | pass |
| Wedding Budget Planner | web | 93 | pass |
| Week Number Finder | web | 96 | pass |
| Weekly Review Template | web | 91 | pass |
| Weight Converter | web | 97 | pass |
| Whitespace Visualizer | web | 94 | pass |
| Wire Size Calculator | web | 95 | pass |
| Word Counter | web | 92 | pass |
| Word Frequency Counter | web | 93 | pass |
| Working Capital Calculator | web | 95 | pass |
| Working Days Calculator | web | 97 | pass |
| Workout Timer (HIIT) | web | 94 | pass |
| World Clock | web | 93 | pass |
| XML Formatter | web | 93 | pass |
| YAML ↔ JSON Converter | web | 92 | pass |
| Zakat Calculator | web | 96 | pass |
| 2FA Code Generator (TOTP) | windows | 96 | pass |
| API Tester | windows | 94 | pass |
| Alarm Clock | windows | 93 | pass |
| App Usage Tracker | windows | 90 | pass |
| Archive Extractor | windows | 95 | pass |
| Attendance Register | windows | 96 | pass |
| Audio Converter | windows | 95 | pass |
| Audio Normalizer | windows | 93 | pass |
| Audio Recorder | windows | 91 | pass |
| Background Remover (simple) | windows | 93 | pass |
| Backup Scheduler | windows | 94 | pass |
| Bank Reconciliation Helper | windows | 95 | pass |
| Barcode Label Maker | windows | 94 | pass |
| Barcode Scanner Billing | windows | 93 | pass |
| Base64 File Encoder | windows | 95 | pass |
| Batch File Copier | windows | 95 | pass |
| Batch Image Converter | windows | 96 | pass |
| Batch Image Resizer | windows | 96 | pass |
| Batch Print Files | windows | 90 | pass |
| Batch Watermark | windows | 94 | pass |
| Battery Health Report | windows | 95 | pass |
| Bill Reminder (desktop) | windows | 95 | pass |
| Bluetooth Device Lister | windows | 91 | pass |
| Bookmark Manager (desktop) | windows | 94 | pass |
| Break Reminder | windows | 93 | pass |
| Brightness Control | windows | 92 | pass |
| Broken Shortcut Cleaner | windows | 93 | pass |
| Browser History Cleaner | windows | 91 | pass |
| Build Artifact Cleaner | windows | 94 | pass |
| Bulk Document Renamer | windows | 94 | pass |
| Bulk File Renamer | windows | 96 | pass |
| Business Dashboard (CSV) | windows | 94 | pass |
| CSV Editor | windows | 90 | pass |
| CSV Merger | windows | 96 | pass |
| CSV Splitter | windows | 96 | pass |
| CSV to Excel | windows | 93 | pass |
| Calculator with History | windows | 94 | pass |
| Cash Book | windows | 94 | pass |
| Certificate Generator | windows | 93 | pass |
| Certificate Viewer | windows | 93 | pass |
| Character Map | windows | 93 | pass |
| Checksum Verifier | windows | 96 | pass |
| Class Timetable Generator | windows | 95 | pass |
| Clinic Appointment Book | windows | 95 | pass |
| Clipboard Manager | windows | 91 | pass |
| Code Line Counter | windows | 91 | pass |
| Color Palette Extractor | windows | 93 | pass |
| Color Picker for Devs | windows | 95 | pass |
| Contact Sheet Maker | windows | 94 | pass |
| Contacts Book | windows | 93 | pass |
| Contract Clause Finder | windows | 92 | pass |
| Countdown Widget | windows | 92 | pass |
| Cron Helper | windows | 94 | pass |
| Customer Database | windows | 93 | pass |
| Customer Ledger (Khata) | windows | 94 | pass |
| DNS Changer | windows | 91 | pass |
| Daily Planner (desktop) | windows | 93 | pass |
| Database Backup Helper | windows | 91 | pass |
| Delivery Challan Maker | windows | 93 | pass |
| Dependency Graph Viewer | windows | 92 | pass |
| Diff Tool | windows | 93 | pass |
| Disk Health Check | windows | 92 | pass |
| Disk Usage Report | windows | 93 | pass |
| Display Resolution Switcher | windows | 91 | pass |
| Document Template Filler | windows | 94 | pass |
| Document Word Counter | windows | 94 | pass |
| Downloads Folder Cleaner | windows | 94 | pass |
| Driver Lister | windows | 93 | pass |
| Duplicate File Finder | windows | 96 | pass |
| E-book Converter (TXT to EPUB) | windows | 91 | pass |
| EXIF Cleaner | windows | 96 | pass |
| Empty Folder Cleaner | windows | 95 | pass |
| Encoding Converter | windows | 95 | pass |
| Encrypted Backup | windows | 94 | pass |
| Env Switcher | windows | 93 | pass |
| Environment Variables Editor | windows | 94 | pass |
| Equation Solver | windows | 95 | pass |
| Event Log Viewer (errors) | windows | 94 | pass |
| Event Ticket Generator | windows | 93 | pass |
| Exam Timetable Maker | windows | 94 | pass |
| Excel to CSV (batch) | windows | 93 | pass |
| Expense Book (business) | windows | 93 | pass |
| Expense Tracker (desktop) | windows | 95 | pass |
| Fee Collection Register | windows | 95 | pass |
| File Attribute Manager | windows | 94 | pass |
| File Encryptor | windows | 95 | pass |
| File Extension Changer | windows | 95 | pass |
| File Hash Database | windows | 94 | pass |
| File Lister to CSV | windows | 95 | pass |
| File Organizer by Date | windows | 96 | pass |
| File Organizer by Type | windows | 93 | pass |
| File Search by Content | windows | 95 | pass |
| File Shredder | windows | 91 | pass |
| File Splitter & Joiner | windows | 96 | pass |
| File Timestamp Editor | windows | 94 | pass |
| File Type Statistics | windows | 95 | pass |
| File Version Keeper | windows | 92 | pass |
| Filename Cleaner | windows | 95 | pass |
| Find and Replace in Documents | windows | 95 | pass |
| Firewall Rule Helper | windows | 92 | pass |
| Flashcards (desktop) | windows | 93 | pass |
| Focus Mode Blocker | windows | 94 | pass |
| Folder Compare | windows | 96 | pass |
| Folder Lock (password) | windows | 93 | pass |
| Folder Size Analyzer | windows | 96 | pass |
| Folder Sync (Mirror) | windows | 95 | pass |
| Folder Tree Exporter | windows | 95 | pass |
| Folder Watcher | windows | 92 | pass |
| Font Viewer | windows | 91 | pass |
| GIF Maker | windows | 95 | pass |
| GST/Sales Tax Report | windows | 93 | pass |
| Git Repo Stats | windows | 93 | pass |
| Graph Plotter | windows | 93 | pass |
| Gym Member Manager | windows | 95 | pass |
| Habit Tracker (desktop) | windows | 93 | pass |
| Hash Calculator | windows | 96 | pass |
| Hash Verifier for Downloads | windows | 94 | pass |
| Hidden Files Viewer | windows | 92 | pass |
| Hosts File Editor | windows | 94 | pass |
| Hotkey Launcher | windows | 91 | pass |
| ID Card Generator | windows | 93 | pass |
| IP Address Info | windows | 95 | pass |
| Icon Converter (ICO) | windows | 93 | pass |
| Image Border Adder | windows | 94 | pass |
| Image Compressor | windows | 94 | pass |
| Image Cropper (batch) | windows | 95 | pass |
| Image Duplicate Finder | windows | 95 | pass |
| Image Folder Gallery Exporter | windows | 92 | pass |
| Image Grayscale Converter | windows | 95 | pass |
| Image Metadata Viewer | windows | 93 | pass |
| Image Splitter (grid) | windows | 95 | pass |
| Image to PDF | windows | 95 | pass |
| Installed Apps Lister | windows | 94 | pass |
| Internet Usage Monitor | windows | 91 | pass |
| Inventory Manager (shop) | windows | 95 | pass |
| Invoice Generator (desktop) | windows | 96 | pass |
| JSON Viewer (desktop) | windows | 92 | pass |
| Journal (desktop) | windows | 92 | pass |
| Keep Awake | windows | 91 | pass |
| Kids Learning Games | windows | 91 | pass |
| Label Printer | windows | 93 | pass |
| Large File Finder | windows | 96 | pass |
| Lecture Notes Organizer | windows | 91 | pass |
| Library Manager | windows | 94 | pass |
| License Header Adder | windows | 93 | pass |
| Line Ending Converter | windows | 95 | pass |
| Local Web Server | windows | 94 | pass |
| Log File Viewer | windows | 93 | pass |
| Login Event Viewer | windows | 91 | pass |
| Long Path Finder | windows | 94 | pass |
| Loyalty Points Tracker | windows | 92 | pass |
| MP3 Tag Editor | windows | 94 | pass |
| Mail Merge (Excel + Template) | windows | 92 | pass |
| Markdown Editor | windows | 90 | pass |
| Markdown to PDF | windows | 94 | pass |
| Marks Sheet Calculator | windows | 94 | pass |
| Math Worksheet Printer | windows | 96 | pass |
| Matrix Solver | windows | 95 | pass |
| Media Library Indexer | windows | 91 | pass |
| Meeting Timer | windows | 92 | pass |
| Mind Map Maker | windows | 92 | pass |
| Mock Server | windows | 94 | pass |
| Network Speed Test | windows | 90 | pass |
| Node Modules Cleaner | windows | 95 | pass |
| Notes to Text Exporter | windows | 91 | pass |
| Old File Archiver | windows | 95 | pass |
| Open Ports Viewer | windows | 92 | pass |
| Order Tracker | windows | 93 | pass |
| PDF Compressor | windows | 92 | pass |
| PDF Merger | windows | 95 | pass |
| PDF Metadata Editor | windows | 94 | pass |
| PDF Page Extractor | windows | 95 | pass |
| PDF Page Numberer | windows | 94 | pass |
| PDF Page Rotator | windows | 95 | pass |
| PDF Password Protect | windows | 94 | pass |
| PDF Splitter | windows | 94 | pass |
| PDF Text Extractor | windows | 95 | pass |
| PDF Unlocker (own files) | windows | 93 | pass |
| PDF Watermark | windows | 93 | pass |
| PDF to Images | windows | 93 | pass |
| Passport Photo Maker | windows | 92 | pass |
| Password Generator (desktop) | windows | 95 | pass |
| Password Manager (local) | windows | 94 | pass |
| Password-protected Notes | windows | 94 | pass |
| Path Copier | windows | 92 | pass |
| Payroll Manager | windows | 94 | pass |
| Periodic Table (desktop) | windows | 93 | pass |
| Permission Auditor | windows | 90 | pass |
| Pharmacy Stock Expiry Tracker | windows | 94 | pass |
| Photo Collage Builder | windows | 93 | pass |
| Photo Deduplicator (visual) | windows | 91 | pass |
| Photo Print Layout | windows | 95 | pass |
| Photo Renamer by EXIF Date | windows | 93 | pass |
| Photo Rotator by EXIF | windows | 94 | pass |
| Ping and Port Checker | windows | 93 | pass |
| Point of Sale (POS) Lite | windows | 93 | pass |
| Pomodoro Timer (tray) | windows | 93 | pass |
| Port Killer | windows | 93 | pass |
| Power Plan Switcher | windows | 92 | pass |
| Presentation Timer | windows | 93 | pass |
| Print Queue Manager | windows | 93 | pass |
| Printer Manager | windows | 92 | pass |
| Privacy Cleaner | windows | 90 | pass |
| Process Monitor | windows | 94 | pass |
| Project Template Generator | windows | 93 | pass |
| Pronunciation Practice | windows | 91 | pass |
| Python Venv Manager | windows | 92 | pass |
| Question Paper Generator | windows | 95 | pass |
| Quick Launcher | windows | 91 | pass |
| Quick Notes Hotkey | windows | 93 | pass |
| Quiz Maker (desktop) | windows | 93 | pass |
| Quotation Generator (desktop) | windows | 95 | pass |
| Quran Reading Tracker | windows | 94 | pass |
| README Generator | windows | 93 | pass |
| Random Key Generator | windows | 94 | pass |
| Real Estate Listings Manager | windows | 91 | pass |
| Receipt Printer (thermal) | windows | 93 | pass |
| Recent Files Finder | windows | 96 | pass |
| Recycle Bin Reporter | windows | 91 | pass |
| Regex Tester (desktop) | windows | 91 | pass |
| Registry Backup Tool | windows | 94 | pass |
| Reminder Popup | windows | 93 | pass |
| Rent Collection Manager | windows | 95 | pass |
| Rental Equipment Tracker | windows | 93 | pass |
| Report Card Generator | windows | 94 | pass |
| Requirements Checker | windows | 93 | pass |
| Restaurant Order Taker | windows | 93 | pass |
| Restore Point Creator | windows | 92 | pass |
| Resume Formatter | windows | 93 | pass |
| SQLite Browser (lite) | windows | 94 | pass |
| SSH Key Generator | windows | 93 | pass |
| Sales Register | windows | 93 | pass |
| Scanned Page Cleaner | windows | 92 | pass |
| School Result Processor | windows | 94 | pass |
| Screen Color Picker | windows | 92 | pass |
| Screen Locker Timer | windows | 91 | pass |
| Screen Recorder | windows | 91 | pass |
| Screenshot Tool | windows | 92 | pass |
| Screenshot to Code Notes | windows | 91 | pass |
| Secure Clipboard Clear | windows | 91 | pass |
| Secure File Shredder | windows | 91 | pass |
| Secure Notes Vault | windows | 92 | pass |
| Sensitive Data Finder | windows | 93 | pass |
| Service Manager | windows | 92 | pass |
| Shortcut Creator | windows | 91 | pass |
| Shutdown Timer | windows | 93 | pass |
| Slideshow Maker | windows | 92 | pass |
| Snippet Library | windows | 93 | pass |
| Startup Apps Manager | windows | 92 | pass |
| Startup Folder Manager | windows | 92 | pass |
| Startup Malware Checker | windows | 89 | pass |
| Steganography Tool | windows | 93 | pass |
| Sticky Notes | windows | 92 | pass |
| Stock Valuation | windows | 93 | pass |
| Student Attendance (desktop) | windows | 92 | pass |
| Study Planner (desktop) | windows | 94 | pass |
| Subtitle Converter | windows | 94 | pass |
| Subtitle Shifter | windows | 96 | pass |
| Supplier Ledger | windows | 93 | pass |
| Symlink Creator | windows | 93 | pass |
| System Info Viewer | windows | 93 | pass |
| TODO Comment Finder | windows | 91 | pass |
| Table Extractor from PDF | windows | 91 | pass |
| Tailor Order Book | windows | 92 | pass |
| Temp Files Cleaner | windows | 94 | pass |
| Temperature Monitor | windows | 89 | pass |
| Text Encryptor (desktop) | windows | 94 | pass |
| Text Expander | windows | 92 | pass |
| Text File Merger | windows | 95 | pass |
| Thumbnail Generator | windows | 94 | pass |
| Time Tracker (desktop) | windows | 93 | pass |
| Timestamp Converter | windows | 95 | pass |
| To-Do Desktop | windows | 93 | pass |
| Typing Speed Test (desktop) | windows | 93 | pass |
| Typing Tutor (desktop) | windows | 92 | pass |
| USB Autorun Guard | windows | 92 | pass |
| UUID and Token Generator | windows | 94 | pass |
| Unit Circle Trainer | windows | 92 | pass |
| Unit Converter (desktop) | windows | 94 | pass |
| Uptime Tracker | windows | 90 | pass |
| Video Compressor | windows | 95 | pass |
| Video Cutter | windows | 94 | pass |
| Video Merger | windows | 92 | pass |
| Video Thumbnail Extractor | windows | 94 | pass |
| Video to Images | windows | 96 | pass |
| Vocabulary Trainer | windows | 93 | pass |
| Volume Mixer Shortcuts | windows | 90 | pass |
| Wallpaper Changer | windows | 91 | pass |
| Webcam Snapshot | windows | 90 | pass |
| Webcam Usage Monitor | windows | 93 | pass |
| Webhook Receiver | windows | 93 | pass |
| Window Always on Top | windows | 92 | pass |
| Windows Update History | windows | 92 | pass |
| Wi‑Fi Analyzer | windows | 93 | pass |
| Wi‑Fi Device Scanner | windows | 92 | pass |
| Wi‑Fi Password Viewer | windows | 93 | pass |
| Word to PDF (batch) | windows | 92 | pass |
| Workshop Job Cards | windows | 93 | pass |
| World Clock (desktop) | windows | 93 | pass |
| Zip Batch Compressor | windows | 95 | pass |
