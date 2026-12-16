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

**0 of 205 built apps pass. Average score 46.4/100.**

Regenerate with `python quality/score.py`. CI runs `python quality/score.py --check`.

| App | Platform | Score | Result |
|---|---|---|---|
| Age Calculator (mobile) | android | 54 | FAIL: not reviewed yet; score below 70 |
| Area Measure (Marla) | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Attendance Calculator (mobile) | android | 60 | FAIL: not reviewed yet; score below 70 |
| Bill Reminders | android | 49 | FAIL: not reviewed yet; score below 70 |
| Birthday Reminder | android | 55 | FAIL: not reviewed yet; score below 70 |
| Blood Pressure Diary | android | 53 | FAIL: not reviewed yet; score below 70 |
| Blood Sugar Diary | android | 51 | FAIL: not reviewed yet; score below 70 |
| Body Measurements Log | android | 51 | FAIL: not reviewed yet; score below 70 |
| Budget Planner | android | 55 | FAIL: not reviewed yet; score below 70 |
| CGPA Calculator (mobile) | android | 56 | FAIL: not reviewed yet; score below 70 |
| Calorie Tracker | android | 56 | FAIL: not reviewed yet; score below 70 |
| Calories Burned Estimator | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Car Maintenance Log | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Cash Counter | android | 44 | FAIL: not reviewed yet; score below 70 |
| Chemistry Molar Mass | android | 54 | FAIL: not reviewed yet; score below 70 |
| Committee (BC) Tracker | android | 60 | FAIL: not reviewed yet; score below 70 |
| Credit Card Due Tracker | android | 53 | FAIL: not reviewed yet; score below 70 |
| Currency Converter (mobile) | android | 50 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Daily Cash Book | android | 60 | FAIL: not reviewed yet; score below 70 |
| Daily Sales Book | android | 39 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Date Calculator | android | 50 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Debt Payoff Planner | android | 56 | FAIL: not reviewed yet; score below 70 |
| Decision Maker | android | 48 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Discount Calculator (mobile) | android | 49 | FAIL: not reviewed yet; score below 70 |
| Donation Tracker | android | 51 | FAIL: not reviewed yet; score below 70 |
| Equation Solver (mobile) | android | 56 | FAIL: not reviewed yet; score below 70 |
| Event Countdown | android | 54 | FAIL: not reviewed yet; score below 70 |
| Exam Countdown | android | 56 | FAIL: not reviewed yet; score below 70 |
| Expense Tracker | android | 49 | FAIL: not reviewed yet; score below 70 |
| Fasting Days Tracker | android | 56 | FAIL: not reviewed yet; score below 70 |
| Flight Countdown | android | 56 | FAIL: not reviewed yet; score below 70 |
| Fraction Calculator (mobile) | android | 60 | FAIL: not reviewed yet; score below 70 |
| Fuel Expense Log | android | 53 | FAIL: not reviewed yet; score below 70 |
| Fuel Stops Planner | android | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| GPA Calculator (mobile) | android | 54 | FAIL: not reviewed yet; score below 70 |
| Gas Cylinder Tracker | android | 51 | FAIL: not reviewed yet; score below 70 |
| Gift Planner | android | 39 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Gold Rate Calculator | android | 50 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Grocery Budget | android | 51 | FAIL: not reviewed yet; score below 70 |
| Habit Breaker | android | 55 | FAIL: not reviewed yet; score below 70 |
| Heart Rate Zones | android | 56 | FAIL: not reviewed yet; score below 70 |
| Hours Worked Log | android | 56 | FAIL: not reviewed yet; score below 70 |
| Hydration for Ramadan | android | 56 | FAIL: not reviewed yet; score below 70 |
| Kids Pocket Money | android | 56 | FAIL: not reviewed yet; score below 70 |
| Loan EMI Calculator (mobile) | android | 56 | FAIL: not reviewed yet; score below 70 |
| Luggage Weight Check | android | 56 | FAIL: not reviewed yet; score below 70 |
| Maid Attendance | android | 56 | FAIL: not reviewed yet; score below 70 |
| Milk Delivery Log | android | 56 | FAIL: not reviewed yet; score below 70 |
| Multiplication Tables | android | 51 | FAIL: not reviewed yet; score below 70 |
| Net Worth Tracker | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Newspaper Bill Log | android | 51 | FAIL: not reviewed yet; score below 70 |
| Percentage Calculator (mobile) | android | 48 | FAIL: not reviewed yet; score below 70 |
| Period & Cycle Tracker | android | 51 | FAIL: not reviewed yet; score below 70 |
| Petrol Cost Splitter | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Physics Solver | android | 54 | FAIL: not reviewed yet; score below 70 |
| Pill Count Tracker | android | 60 | FAIL: not reviewed yet; score below 70 |
| Pregnancy Week Tracker | android | 51 | FAIL: not reviewed yet; score below 70 |
| Profit Calculator | android | 56 | FAIL: not reviewed yet; score below 70 |
| Profit Margin (mobile) | android | 56 | FAIL: not reviewed yet; score below 70 |
| Pros and Cons | android | 51 | FAIL: not reviewed yet; score below 70 |
| Random Number & Dice | android | 56 | FAIL: not reviewed yet; score below 70 |
| Reading Tracker | android | 51 | FAIL: not reviewed yet; score below 70 |
| Recurring Deposit Calculator | android | 35 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Rent Tracker | android | 51 | FAIL: not reviewed yet; score below 70 |
| Road Trip Splitter | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Running Pace Calculator | android | 56 | FAIL: not reviewed yet; score below 70 |
| Salary Book | android | 51 | FAIL: not reviewed yet; score below 70 |
| Salary Calculator | android | 56 | FAIL: not reviewed yet; score below 70 |
| Savings Goals | android | 54 | FAIL: not reviewed yet; score below 70 |
| School Fee Tracker | android | 51 | FAIL: not reviewed yet; score below 70 |
| Shift Calendar | android | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Shop Khata | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Shopping Price Compare | android | 43 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Sleep Timer & Log | android | 51 | FAIL: not reviewed yet; score below 70 |
| Split Bills | android | 54 | FAIL: not reviewed yet; score below 70 |
| Squat Challenge | android | 56 | FAIL: not reviewed yet; score below 70 |
| Staff Attendance | android | 39 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Statistics Calculator (mobile) | android | 53 | FAIL: not reviewed yet; score below 70 |
| Subscription Tracker | android | 56 | FAIL: not reviewed yet; score below 70 |
| Supplier Payments | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Time Tracker | android | 49 | FAIL: not reviewed yet; score below 70 |
| Time Zone Helper | android | 54 | FAIL: not reviewed yet; score below 70 |
| Tip & Split Calculator | android | 56 | FAIL: not reviewed yet; score below 70 |
| Tip Calculator (mobile) | android | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Udhaar (Credit) Book | android | 39 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Unit Circle Quiz | android | 60 | FAIL: not reviewed yet; score below 70 |
| Unit Converter | android | 49 | FAIL: not reviewed yet; score below 70 |
| Utility Meter Readings | android | 56 | FAIL: not reviewed yet; score below 70 |
| Wallet Balance Tracker | android | 53 | FAIL: not reviewed yet; score below 70 |
| Wedding Expense Tracker | android | 49 | FAIL: not reviewed yet; score below 70 |
| Weight Loss Goal | android | 51 | FAIL: not reviewed yet; score below 70 |
| Workout Log | android | 53 | FAIL: not reviewed yet; score below 70 |
| Zakat Calculator (mobile) | android | 51 | FAIL: not reviewed yet; score below 70 |
| Add Days to Date | web | 43 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Age Calculator | web | 54 | FAIL: not reviewed yet; score below 70 |
| Angle Converter | web | 15 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Area Converter | web | 20 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| BMI Calculator | web | 56 | FAIL: not reviewed yet; score below 70 |
| Base64 Encoder/Decoder | web | 56 | FAIL: not reviewed yet; score below 70 |
| Break-even Calculator | web | 51 | FAIL: not reviewed yet; score below 70 |
| Budget Planner 50/30/20 | web | 51 | FAIL: not reviewed yet; score below 70 |
| Bulk Text Prefix/Suffix | web | 20 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| CAGR Calculator | web | 56 | FAIL: not reviewed yet; score below 70 |
| CSV to JSON Converter | web | 56 | FAIL: not reviewed yet; score below 70 |
| Car Loan Calculator | web | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Case Converter | web | 43 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Chmod Calculator | web | 58 | FAIL: not reviewed yet; score below 70 |
| Color Converter | web | 58 | FAIL: not reviewed yet; score below 70 |
| Compound Interest Calculator | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Contrast Checker | web | 43 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Credit Card Payoff Calculator | web | 46 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Data Size Converter | web | 15 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Date Difference Calculator | web | 50 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Discount Calculator | web | 33 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Emergency Fund Calculator | web | 31 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Energy Converter | web | 15 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Expense Splitter | web | 50 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Find and Replace | web | 60 | FAIL: not reviewed yet; score below 70 |
| Fuel Cost Calculator | web | 31 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| GPA Calculator | web | 56 | FAIL: not reviewed yet; score below 70 |
| HTML Entity Encoder | web | 36 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Hash Generator | web | 25 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Heart Rate Zone Calculator | web | 51 | FAIL: not reviewed yet; score below 70 |
| Ideal Weight Calculator | web | 51 | FAIL: not reviewed yet; score below 70 |
| Inflation Impact Calculator | web | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| JSON Formatter & Validator | web | 56 | FAIL: not reviewed yet; score below 70 |
| JSON to CSV Converter | web | 58 | FAIL: not reviewed yet; score below 70 |
| JWT Decoder | web | 49 | FAIL: not reviewed yet; score below 70 |
| Keyword Density Checker | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| LCM and HCF Calculator | web | 58 | FAIL: not reviewed yet; score below 70 |
| Land Area Calculator (Marla/Kanal) | web | 35 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Length Converter | web | 25 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Line Numberer | web | 51 | FAIL: not reviewed yet; score below 70 |
| Loan EMI Calculator | web | 60 | FAIL: not reviewed yet; score below 70 |
| Lorem Ipsum Generator | web | 57 | FAIL: not reviewed yet; score below 70 |
| Marks Percentage Calculator | web | 51 | FAIL: not reviewed yet; score below 70 |
| Markup Calculator | web | 51 | FAIL: not reviewed yet; score below 70 |
| Net Worth Calculator | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Number Base Converter | web | 60 | FAIL: not reviewed yet; score below 70 |
| One Rep Max Calculator | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Pace Calculator | web | 60 | FAIL: not reviewed yet; score below 70 |
| Paint Calculator | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Password Generator | web | 60 | FAIL: not reviewed yet; score below 70 |
| Percentage Calculator | web | 42 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Power Converter | web | 15 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Pregnancy Due Date Calculator | web | 51 | FAIL: not reviewed yet; score below 70 |
| Pressure Converter | web | 15 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Prime Number Checker | web | 60 | FAIL: not reviewed yet; score below 70 |
| Profit Margin Calculator | web | 51 | FAIL: not reviewed yet; score below 70 |
| Quadratic Equation Solver | web | 50 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Query String Parser | web | 54 | FAIL: not reviewed yet; score below 70 |
| ROI Calculator | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Readability Score | web | 53 | FAIL: not reviewed yet; score below 70 |
| Remove Duplicate Lines | web | 36 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| SIP Investment Planner | web | 56 | FAIL: not reviewed yet; score below 70 |
| Sales Tax / GST Calculator | web | 25 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Savings Goal Tracker | web | 56 | FAIL: not reviewed yet; score below 70 |
| Sort Lines | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Speed Converter | web | 15 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Temperature Converter | web | 33 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Text Cleaner | web | 36 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Tile Calculator | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Time Converter | web | 35 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Tip Calculator | web | 56 | FAIL: not reviewed yet; score below 70 |
| URL Encoder/Decoder | web | 51 | FAIL: not reviewed yet; score below 70 |
| UUID Generator | web | 20 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Unix Timestamp Converter | web | 51 | FAIL: not reviewed yet; score below 70 |
| Volume Converter | web | 15 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Water Intake Calculator | web | 25 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Weight Converter | web | 15 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Word Counter | web | 38 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Zakat Calculator | web | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Batch Image Converter | windows | 26 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Batch Image Resizer | windows | 55 | FAIL: not reviewed yet; score below 70 |
| Bulk File Renamer | windows | 60 | FAIL: not reviewed yet; score below 70 |
| Color Palette Extractor | windows | 33 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Contact Sheet Maker | windows | 25 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Duplicate File Finder | windows | 60 | FAIL: not reviewed yet; score below 70 |
| EXIF Cleaner | windows | 40 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Empty Folder Cleaner | windows | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| File Organizer by Date | windows | 50 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| File Organizer by Type | windows | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Folder Size Analyzer | windows | 43 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Icon Converter (ICO) | windows | 51 | FAIL: not reviewed yet; score below 70 |
| Image Border Adder | windows | 35 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Image Compressor | windows | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Image Grayscale Converter | windows | 26 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Image Metadata Viewer | windows | 44 | FAIL: not reviewed yet; score below 70 |
| Image Splitter (grid) | windows | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Image to PDF | windows | 51 | FAIL: not reviewed yet; score below 70 |
| Large File Finder | windows | 41 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| PDF Merger | windows | 36 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| PDF Metadata Editor | windows | 21 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| PDF Page Extractor | windows | 30 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| PDF Page Numberer | windows | 51 | FAIL: not reviewed yet; score below 70 |
| PDF Page Rotator | windows | 25 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| PDF Password Protect | windows | 60 | FAIL: not reviewed yet; score below 70 |
| PDF Splitter | windows | 45 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| PDF Text Extractor | windows | 41 | FAIL: not reviewed yet; score below 70 |
| PDF Unlocker (own files) | windows | 46 | FAIL: not reviewed yet; score below 70 |
| PDF Watermark | windows | 56 | FAIL: not reviewed yet; score below 70 |
| Photo Renamer by EXIF Date | windows | 21 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Photo Rotator by EXIF | windows | 20 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Thumbnail Generator | windows | 30 | FAIL: fewer than 3 tests, 5 assertions or no bad-input test; not reviewed yet; score below 70 |
| Video to Images | windows | 60 | FAIL: not reviewed yet; score below 70 |
