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

**428 of 428 built apps pass. Average score 93.8/100.**

Regenerate with `python quality/score.py`. CI runs `python quality/score.py --check`.

| App | Platform | Score | Result |
|---|---|---|---|
| Age Calculator (mobile) | android | 92 | pass |
| Allergy Card | android | 92 | pass |
| Appointments Book | android | 93 | pass |
| Area Measure (Marla) | android | 95 | pass |
| Attendance Calculator (mobile) | android | 94 | pass |
| BMI & Body Tracker | android | 94 | pass |
| Baby Care Log | android | 93 | pass |
| Bill Reminders | android | 92 | pass |
| Birthday Reminder | android | 93 | pass |
| Blood Pressure Diary | android | 92 | pass |
| Blood Sugar Diary | android | 94 | pass |
| Body Measurements Log | android | 92 | pass |
| Budget Planner | android | 95 | pass |
| CGPA Calculator (mobile) | android | 95 | pass |
| Calculator with History | android | 93 | pass |
| Calorie Tracker | android | 93 | pass |
| Calories Burned Estimator | android | 93 | pass |
| Car Maintenance Log | android | 93 | pass |
| Cash Counter | android | 92 | pass |
| Checklists | android | 92 | pass |
| Chemistry Molar Mass | android | 91 | pass |
| Chore Rotation | android | 93 | pass |
| Class Timetable | android | 93 | pass |
| Committee (BC) Tracker | android | 94 | pass |
| Contact Follow-up | android | 92 | pass |
| Credit Card Due Tracker | android | 93 | pass |
| Currency Converter (mobile) | android | 93 | pass |
| Currency Quick Convert | android | 93 | pass |
| Customer List | android | 92 | pass |
| Daily Cash Book | android | 93 | pass |
| Daily Gratitude | android | 92 | pass |
| Daily Planner | android | 92 | pass |
| Daily Sales Book | android | 95 | pass |
| Date Calculator | android | 94 | pass |
| Debt Payoff Planner | android | 94 | pass |
| Decision Maker | android | 90 | pass |
| Delivery Tracker | android | 94 | pass |
| Discount Calculator (mobile) | android | 94 | pass |
| Doctor Visit Notes | android | 93 | pass |
| Donation Tracker | android | 93 | pass |
| Electricity Bill Calculator (PK) | android | 91 | pass |
| Equation Solver (mobile) | android | 92 | pass |
| Event Countdown | android | 93 | pass |
| Exam Countdown | android | 93 | pass |
| Expense Book | android | 93 | pass |
| Expense Tracker | android | 94 | pass |
| Family Calendar | android | 93 | pass |
| Family Contacts Card | android | 93 | pass |
| Family Shopping List | android | 93 | pass |
| Fasting Days Tracker | android | 93 | pass |
| Fasting Tracker | android | 92 | pass |
| Field Visit Log | android | 92 | pass |
| Flashcards (mobile) | android | 94 | pass |
| Flight Countdown | android | 93 | pass |
| Formula Book | android | 92 | pass |
| Fraction Calculator (mobile) | android | 95 | pass |
| Fuel Expense Log | android | 93 | pass |
| Fuel Stops Planner | android | 93 | pass |
| GPA Calculator (mobile) | android | 95 | pass |
| Gas Cylinder Tracker | android | 93 | pass |
| Gift Planner | android | 90 | pass |
| Goal Tracker | android | 92 | pass |
| Gold Rate Calculator | android | 94 | pass |
| Grocery Budget | android | 93 | pass |
| HIIT Interval Timer | android | 91 | pass |
| Habit Breaker | android | 92 | pass |
| Habit Tracker | android | 93 | pass |
| Heart Rate Zones | android | 93 | pass |
| Hijri Calendar | android | 93 | pass |
| Home Inventory (mobile) | android | 93 | pass |
| Home Maintenance | android | 93 | pass |
| Homework Tracker | android | 93 | pass |
| Hotel Booking Notes | android | 93 | pass |
| Hours Worked Log | android | 93 | pass |
| Hydration for Ramadan | android | 93 | pass |
| Income Tax Calculator (PK) | android | 94 | pass |
| Inventory (mobile) | android | 93 | pass |
| Invoice Maker (mobile) | android | 93 | pass |
| Kids Pocket Money | android | 92 | pass |
| Kids Reward Stars | android | 92 | pass |
| Laundry Tracker | android | 93 | pass |
| Life Goals Board | android | 92 | pass |
| Load Shedding Schedule | android | 94 | pass |
| Loan EMI Calculator (mobile) | android | 97 | pass |
| Luggage Weight Check | android | 93 | pass |
| Maid Attendance | android | 93 | pass |
| Math Quiz | android | 93 | pass |
| Meal Planner (mobile) | android | 92 | pass |
| Meeting Notes | android | 93 | pass |
| Milk Delivery Log | android | 93 | pass |
| Mood Diary | android | 92 | pass |
| Multiplication Tables | android | 94 | pass |
| Namaz Tracker | android | 94 | pass |
| Net Worth Tracker | android | 93 | pass |
| Newspaper Bill Log | android | 93 | pass |
| Notes | android | 94 | pass |
| Offline Notes for Trips | android | 92 | pass |
| Order Book | android | 94 | pass |
| Packing Checklist | android | 93 | pass |
| Parking Spot Saver | android | 91 | pass |
| Party Planner | android | 93 | pass |
| Password-free Bookmarks | android | 93 | pass |
| Percentage Calculator (mobile) | android | 94 | pass |
| Period & Cycle Tracker | android | 94 | pass |
| Periodic Table (mobile) | android | 94 | pass |
| Pet Care | android | 93 | pass |
| Petrol Cost Splitter | android | 94 | pass |
| Physics Solver | android | 93 | pass |
| Pill Count Tracker | android | 94 | pass |
| Places Visited Log | android | 92 | pass |
| Plank Timer | android | 92 | pass |
| Plant Care | android | 92 | pass |
| Pregnancy Week Tracker | android | 94 | pass |
| Price List | android | 93 | pass |
| Profit Calculator | android | 94 | pass |
| Profit Margin (mobile) | android | 94 | pass |
| Pros and Cons | android | 92 | pass |
| Quiz Maker (mobile) | android | 92 | pass |
| Quotation Maker (mobile) | android | 92 | pass |
| Quran Recitation Tracker | android | 94 | pass |
| Random Number & Dice | android | 92 | pass |
| Reading Tracker | android | 92 | pass |
| Receipt Maker | android | 94 | pass |
| Recipe Book | android | 92 | pass |
| Recurring Deposit Calculator | android | 94 | pass |
| Rent Tracker | android | 93 | pass |
| Rental Tracker | android | 92 | pass |
| Road Trip Splitter | android | 93 | pass |
| Running Pace Calculator | android | 95 | pass |
| Sadaqah Tracker | android | 93 | pass |
| Salary Book | android | 93 | pass |
| Salary Calculator | android | 93 | pass |
| Sales Counter | android | 93 | pass |
| Savings Goals | android | 92 | pass |
| School Fee Tracker | android | 94 | pass |
| Screen Time Notes | android | 92 | pass |
| Service Job Tracker | android | 93 | pass |
| Shift Calendar | android | 93 | pass |
| Shop Khata | android | 94 | pass |
| Shopping List | android | 94 | pass |
| Shopping Price Compare | android | 93 | pass |
| Simple Calendar Notes | android | 93 | pass |
| Sleep Timer & Log | android | 93 | pass |
| Split Bills | android | 93 | pass |
| Squat Challenge | android | 92 | pass |
| Staff Attendance | android | 93 | pass |
| Statistics Calculator (mobile) | android | 92 | pass |
| Stock Portfolio Notes | android | 93 | pass |
| Study Timer | android | 92 | pass |
| Subscription Tracker | android | 94 | pass |
| Supplier Payments | android | 93 | pass |
| Symptom Tracker | android | 93 | pass |
| Tailor Measurements | android | 93 | pass |
| Tasbeeh Counter | android | 94 | pass |
| Tenant Manager | android | 94 | pass |
| Time Tracker | android | 94 | pass |
| Time Zone Helper | android | 94 | pass |
| Tip & Split Calculator | android | 93 | pass |
| Tip Calculator (mobile) | android | 92 | pass |
| To-Do & Tasks | android | 92 | pass |
| Travel Documents Vault | android | 92 | pass |
| Travel Expenses | android | 93 | pass |
| Trip Planner | android | 93 | pass |
| Udhaar (Credit) Book | android | 92 | pass |
| Unit Circle Quiz | android | 92 | pass |
| Unit Converter | android | 94 | pass |
| Utility Meter Readings | android | 93 | pass |
| Vaccination Card | android | 93 | pass |
| Wallet Balance Tracker | android | 94 | pass |
| Wardrobe Organizer | android | 92 | pass |
| Water Tanker Log | android | 93 | pass |
| Wedding Expense Tracker | android | 93 | pass |
| Weight Loss Goal | android | 93 | pass |
| Workout Log | android | 93 | pass |
| World Clock (mobile) | android | 92 | pass |
| Zakat Calculator (mobile) | android | 95 | pass |
| .gitignore Builder | web | 92 | pass |
| API Request Builder | web | 93 | pass |
| Acronym Generator | web | 92 | pass |
| Add Days to Date | web | 97 | pass |
| Age Calculator | web | 95 | pass |
| Anagram Finder | web | 94 | pass |
| Angle Converter | web | 95 | pass |
| Area Converter | web | 97 | pass |
| BMI Calculator | web | 96 | pass |
| Base64 Encoder/Decoder | web | 97 | pass |
| Bill Reminder Planner | web | 93 | pass |
| Box Shadow Generator | web | 93 | pass |
| Braille Translator | web | 93 | pass |
| Break-even Calculator | web | 94 | pass |
| Budget Planner 50/30/20 | web | 95 | pass |
| Bulk Text Prefix/Suffix | web | 94 | pass |
| CAGR Calculator | web | 95 | pass |
| CSS Gradient Generator | web | 93 | pass |
| CSV Viewer | web | 91 | pass |
| CSV to JSON Converter | web | 96 | pass |
| Car Loan Calculator | web | 95 | pass |
| Case Converter | web | 95 | pass |
| Case Converter for Code | web | 93 | pass |
| Character Counter for Social | web | 92 | pass |
| Chmod Calculator | web | 96 | pass |
| Citation Generator | web | 92 | pass |
| Color Converter | web | 95 | pass |
| Committee (ROSCA) Planner | web | 94 | pass |
| Compound Interest Calculator | web | 95 | pass |
| Contrast Checker | web | 97 | pass |
| Countdown Timer | web | 95 | pass |
| Cover Letter Builder | web | 94 | pass |
| Credit Card Payoff Calculator | web | 95 | pass |
| Cron Expression Explainer | web | 96 | pass |
| Crontab Generator | web | 93 | pass |
| Currency Converter (offline rates) | web | 94 | pass |
| Currency Denomination Counter | web | 97 | pass |
| Data Size Converter | web | 96 | pass |
| Date Difference Calculator | web | 97 | pass |
| Debt Snowball Planner | web | 96 | pass |
| Depreciation Calculator | web | 94 | pass |
| Discount Calculator | web | 93 | pass |
| Dividend Yield Calculator | web | 93 | pass |
| Dockerfile Linter | web | 92 | pass |
| Eisenhower Matrix | web | 94 | pass |
| Emergency Fund Calculator | web | 94 | pass |
| Energy Converter | web | 95 | pass |
| Env File Validator | web | 93 | pass |
| Epoch Batch Converter | web | 95 | pass |
| Expense Category Analyzer | web | 92 | pass |
| Expense Splitter | web | 96 | pass |
| Find and Replace | web | 96 | pass |
| Fixed Deposit Calculator | web | 95 | pass |
| Freelancer Rate Calculator | web | 95 | pass |
| Fuel Cost Calculator | web | 95 | pass |
| GPA Calculator | web | 96 | pass |
| Git Commit Message Helper | web | 93 | pass |
| Gold Price Calculator | web | 94 | pass |
| HTML Entity Encoder | web | 93 | pass |
| HTML to Markdown Converter | web | 91 | pass |
| HTTP Status Code Reference | web | 94 | pass |
| Hash Generator | web | 94 | pass |
| Headline Analyzer | web | 91 | pass |
| Heart Rate Zone Calculator | web | 95 | pass |
| Hourly to Salary Converter | web | 95 | pass |
| IP Subnet Calculator | web | 97 | pass |
| Ideal Weight Calculator | web | 95 | pass |
| Inflation Impact Calculator | web | 94 | pass |
| Invisible Character Detector | web | 94 | pass |
| Invoice Late Fee Calculator | web | 94 | pass |
| JSON Formatter & Validator | web | 96 | pass |
| JSON Path Tester | web | 93 | pass |
| JSON Schema Validator | web | 93 | pass |
| JSON to CSV Converter | web | 96 | pass |
| JWT Decoder | web | 96 | pass |
| Keyword Density Checker | web | 93 | pass |
| LCM and HCF Calculator | web | 94 | pass |
| Land Area Calculator (Marla/Kanal) | web | 97 | pass |
| Lease vs Loan Calculator | web | 93 | pass |
| Length Converter | web | 95 | pass |
| Letter Writer | web | 90 | pass |
| Line Numberer | web | 94 | pass |
| List Randomizer | web | 95 | pass |
| Loan Comparison Tool | web | 95 | pass |
| Loan EMI Calculator | web | 95 | pass |
| Lorem Ipsum Generator | web | 92 | pass |
| MIME Type Lookup | web | 91 | pass |
| Markdown Previewer | web | 92 | pass |
| Markdown Table Generator | web | 93 | pass |
| Marks Percentage Calculator | web | 97 | pass |
| Markup Calculator | web | 94 | pass |
| Meeting Cost Calculator | web | 95 | pass |
| Meeting Minutes Template | web | 95 | pass |
| Meta Tag Generator | web | 93 | pass |
| Mock Data Generator | web | 92 | pass |
| Morse Code Translator | web | 94 | pass |
| Mortgage Affordability Calculator | web | 94 | pass |
| Name Picker | web | 93 | pass |
| Net Worth Calculator | web | 93 | pass |
| Number Base Converter | web | 96 | pass |
| Number to Urdu Words | web | 93 | pass |
| Number to Words | web | 96 | pass |
| One Rep Max Calculator | web | 93 | pass |
| Pace Calculator | web | 93 | pass |
| Paint Calculator | web | 96 | pass |
| Palindrome Checker | web | 94 | pass |
| Password Generator | web | 96 | pass |
| Pay Raise Calculator | web | 95 | pass |
| Percentage Calculator | web | 94 | pass |
| Plain Text Table Formatter | web | 91 | pass |
| Pocket Money Planner | web | 93 | pass |
| Port Number Reference | web | 90 | pass |
| Power Converter | web | 95 | pass |
| Pregnancy Due Date Calculator | web | 96 | pass |
| Prepayment Savings Calculator | web | 95 | pass |
| Pressure Converter | web | 93 | pass |
| Price per Unit Comparator | web | 96 | pass |
| Prime Number Checker | web | 95 | pass |
| Profit Margin Calculator | web | 94 | pass |
| Quadratic Equation Solver | web | 95 | pass |
| Query String Parser | web | 94 | pass |
| ROI Calculator | web | 94 | pass |
| ROT13 / Caesar Cipher | web | 94 | pass |
| Readability Score | web | 90 | pass |
| Regex Tester | web | 94 | pass |
| Remove Duplicate Lines | web | 96 | pass |
| Rent vs Buy Comparator | web | 94 | pass |
| Retirement Corpus Planner | web | 95 | pass |
| Robots.txt Generator | web | 93 | pass |
| Rule of 72 Calculator | web | 92 | pass |
| SIP Investment Planner | web | 95 | pass |
| SQL Formatter | web | 91 | pass |
| Salary Breakdown Calculator | web | 95 | pass |
| Sales Tax / GST Calculator | web | 94 | pass |
| Savings Goal Tracker | web | 95 | pass |
| Semantic Version Comparator | web | 96 | pass |
| Sentence Splitter | web | 91 | pass |
| Simple Interest Calculator | web | 95 | pass |
| Sitemap XML Generator | web | 93 | pass |
| Slug Generator | web | 94 | pass |
| Sort Lines | web | 95 | pass |
| Speech Timer Estimator | web | 95 | pass |
| Speed Converter | web | 96 | pass |
| Stock Average Calculator | web | 97 | pass |
| Subscription Cost Auditor | web | 93 | pass |
| Temperature Converter | web | 96 | pass |
| Text Cleaner | web | 94 | pass |
| Text Diff Checker | web | 94 | pass |
| Text Escape Tool | web | 94 | pass |
| Text Reverser | web | 93 | pass |
| Text to Columns Splitter | web | 92 | pass |
| Tile Calculator | web | 95 | pass |
| Time Converter | web | 94 | pass |
| Tip Calculator | web | 94 | pass |
| To-Do List | web | 94 | pass |
| URL Encoder/Decoder | web | 94 | pass |
| UUID Generator | web | 95 | pass |
| Unicode Inspector | web | 93 | pass |
| Unix Timestamp Converter | web | 96 | pass |
| Volume Converter | web | 95 | pass |
| Water Intake Calculator | web | 91 | pass |
| Wedding Budget Planner | web | 93 | pass |
| Weight Converter | web | 97 | pass |
| Whitespace Visualizer | web | 94 | pass |
| Word Counter | web | 92 | pass |
| Word Frequency Counter | web | 93 | pass |
| XML Formatter | web | 93 | pass |
| YAML ↔ JSON Converter | web | 92 | pass |
| Zakat Calculator | web | 94 | pass |
| Archive Extractor | windows | 96 | pass |
| Batch File Copier | windows | 94 | pass |
| Batch Image Converter | windows | 96 | pass |
| Batch Image Resizer | windows | 96 | pass |
| Batch Watermark | windows | 94 | pass |
| Bulk Document Renamer | windows | 94 | pass |
| Bulk File Renamer | windows | 96 | pass |
| CSV Merger | windows | 96 | pass |
| CSV Splitter | windows | 96 | pass |
| Certificate Generator | windows | 93 | pass |
| Checksum Verifier | windows | 96 | pass |
| Color Palette Extractor | windows | 93 | pass |
| Contact Sheet Maker | windows | 94 | pass |
| Contract Clause Finder | windows | 92 | pass |
| Disk Usage Report | windows | 93 | pass |
| Document Template Filler | windows | 94 | pass |
| Document Word Counter | windows | 94 | pass |
| Downloads Folder Cleaner | windows | 94 | pass |
| Duplicate File Finder | windows | 96 | pass |
| E-book Converter (TXT to EPUB) | windows | 91 | pass |
| EXIF Cleaner | windows | 96 | pass |
| Empty Folder Cleaner | windows | 95 | pass |
| Encoding Converter | windows | 95 | pass |
| File Attribute Manager | windows | 92 | pass |
| File Extension Changer | windows | 95 | pass |
| File Hash Database | windows | 94 | pass |
| File Lister to CSV | windows | 95 | pass |
| File Organizer by Date | windows | 96 | pass |
| File Organizer by Type | windows | 96 | pass |
| File Search by Content | windows | 95 | pass |
| File Splitter & Joiner | windows | 96 | pass |
| File Timestamp Editor | windows | 92 | pass |
| File Type Statistics | windows | 95 | pass |
| Filename Cleaner | windows | 95 | pass |
| Find and Replace in Documents | windows | 94 | pass |
| Folder Compare | windows | 96 | pass |
| Folder Size Analyzer | windows | 96 | pass |
| Folder Sync (Mirror) | windows | 93 | pass |
| Folder Tree Exporter | windows | 95 | pass |
| GIF Maker | windows | 95 | pass |
| Hidden Files Viewer | windows | 92 | pass |
| ID Card Generator | windows | 93 | pass |
| Icon Converter (ICO) | windows | 95 | pass |
| Image Border Adder | windows | 94 | pass |
| Image Compressor | windows | 95 | pass |
| Image Cropper (batch) | windows | 95 | pass |
| Image Duplicate Finder | windows | 95 | pass |
| Image Folder Gallery Exporter | windows | 92 | pass |
| Image Grayscale Converter | windows | 95 | pass |
| Image Metadata Viewer | windows | 95 | pass |
| Image Splitter (grid) | windows | 95 | pass |
| Image to PDF | windows | 96 | pass |
| Label Printer | windows | 93 | pass |
| Large File Finder | windows | 96 | pass |
| Line Ending Converter | windows | 95 | pass |
| Long Path Finder | windows | 94 | pass |
| Media Library Indexer | windows | 91 | pass |
| Old File Archiver | windows | 95 | pass |
| PDF Merger | windows | 97 | pass |
| PDF Metadata Editor | windows | 94 | pass |
| PDF Page Extractor | windows | 96 | pass |
| PDF Page Numberer | windows | 95 | pass |
| PDF Page Rotator | windows | 95 | pass |
| PDF Password Protect | windows | 96 | pass |
| PDF Splitter | windows | 96 | pass |
| PDF Text Extractor | windows | 96 | pass |
| PDF Unlocker (own files) | windows | 94 | pass |
| PDF Watermark | windows | 95 | pass |
| Passport Photo Maker | windows | 92 | pass |
| Path Copier | windows | 92 | pass |
| Photo Collage Builder | windows | 93 | pass |
| Photo Print Layout | windows | 95 | pass |
| Photo Renamer by EXIF Date | windows | 95 | pass |
| Photo Rotator by EXIF | windows | 95 | pass |
| Recent Files Finder | windows | 96 | pass |
| Report Card Generator | windows | 94 | pass |
| Subtitle Converter | windows | 94 | pass |
| Subtitle Shifter | windows | 96 | pass |
| Text File Merger | windows | 95 | pass |
| Thumbnail Generator | windows | 95 | pass |
| Video Thumbnail Extractor | windows | 94 | pass |
| Video to Images | windows | 96 | pass |
| Zip Batch Compressor | windows | 95 | pass |
