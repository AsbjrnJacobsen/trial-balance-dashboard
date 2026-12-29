"""Expected figures for the made-up bike shop, worked out separately from the code.

The amounts are added up from the account rows in tools/sample_trial_balance.py,
step by step as shown below, and typed in as plain numbers. Nothing here is
computed by the code under test or by the sample generator.

Year to date (YTD), with signs turned so that positive = good for the result:

  Revenue          620,000.00 + 240,000.75 + 40,000.00            =   900,000.75
  Direct costs     380,000.00 + 130,000.45 + 30,000.00            =   540,000.45
  Gross profit     900,000.75 - 540,000.45                        =   360,000.30
  Wages            210,000.00 + 21,000.00 - 11,000.00             =   220,000.00
  Sales costs      14,500.20 + 5,500.00                           =    20,000.20
  Premises         96,000.00 + 18,250.00 + 5,750.00               =   120,000.00
  Administration   12,400.00 + 20,000.00 + 9,600.00 + 3,000.00    =    45,000.00
  Depreciation                                                    =    12,000.00
  Interest         4,500.00 + 499.00 - 764.00 (income)            =     4,235.00
  Fixed costs      220,000.00 + 20,000.20 + 120,000.00
                   + 45,000.00 + 12,000.00 + 4,235.00             =   421,235.20
  Result           360,000.30 - 421,235.20                        =   -61,234.90

  Margin           360,000.30 / 900,000.75                        =         0.40
  Break-even       421,235.20 / 0.40                              = 1,053,088.00
  Safety margin    900,000.75 - 1,053,088.00                      =  -153,087.25

  Equipment        160,000 + 25,000 - 60,000 - 12,000             =   113,000.00
  Current assets   180,000.00 + 42,500.10 + 14,499.90             =   237,000.00
  Assets           113,000.00 + 237,000.00                        =   350,000.00
  Equity           130,000.00 + 40,000.00 - 61,234.90             =   108,765.10
  VAT              112,500.00 - 75,000.00                         =    37,500.00
  Other debt       20,000.00 + 15,000.00                          =    35,000.00
  Debt             118,734.90 + 50,000.00 + 37,500.00 + 35,000.00 =   241,234.90
  Check            108,765.10 + 241,234.90                        =   350,000.00

Same period last year (YTD):

  Revenue          850,000 + 200,000                              = 1,050,000.00
  Direct costs     430,000 + 95,000 + 25,000                      =   550,000.00
  Gross profit     1,050,000 - 550,000                            =   500,000.00
  Fixed costs      198,000 + 32,000 + 108,000 + 40,000
                   + 12,000 + 3,500 - 500                         =   393,000.00
  Result           500,000 - 393,000                              =   107,000.00

Second quarter only:

  This year        460,000 - 276,000 = 184,000 gross profit
                   184,000 - (110,000 + 10,000 + 58,000 + 12,500
                   + 6,000 + 2,400 - 400)                         =   -14,500.00
  Last year        590,000 - 302,000 = 288,000 gross profit
                   288,000 - (99,000 + 16,000 + 53,000 + 11,000
                   + 6,000 + 1,700 - 200)                         =   101,500.00
"""

ACCOUNT_ROWS = 37
TOTAL_ROWS = 26

REVENUE = 900000.75
DIRECT_COSTS = 540000.45
GROSS_PROFIT = 360000.30
WAGES = 220000.00
ADMINISTRATION = 45000.00
RESULT = -61234.90

MARGIN = 0.40
BREAK_EVEN = 1053088.00
SAFETY_MARGIN = -153087.25

ASSETS = 350000.00
EQUITY = 108765.10
DEBT = 241234.90

PREVIOUS_REVENUE = 1050000.00
PREVIOUS_RESULT = 107000.00

PERIOD_RESULT = -14500.00
PREVIOUS_PERIOD_RESULT = 101500.00

LARGEST_REVENUE_ACCOUNT = "Salg af cykler"
LARGEST_REVENUE_AMOUNT = 620000.00
