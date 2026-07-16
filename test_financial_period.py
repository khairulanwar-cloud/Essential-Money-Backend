import unittest
from datetime import datetime
from financial_period import get_month_days, get_salary_date, get_period_bounds_by_offset, get_date_bounds_for_period

class TestFinancialPeriod(unittest.TestCase):
    def test_get_month_days(self):
        self.assertEqual(get_month_days(2026, 1), 31)
        self.assertEqual(get_month_days(2026, 2), 28) # Non-leap year
        self.assertEqual(get_month_days(2028, 2), 29) # Leap year
        self.assertEqual(get_month_days(2026, 4), 30)
        self.assertEqual(get_month_days(2026, 12), 31)

    def test_get_salary_date(self):
        # Normal day
        self.assertEqual(get_salary_date(2026, 7, 25), datetime(2026, 7, 25))
        # Cap to max month days
        self.assertEqual(get_salary_date(2026, 2, 30), datetime(2026, 2, 28))
        self.assertEqual(get_salary_date(2028, 2, 30), datetime(2028, 2, 29))
        self.assertEqual(get_salary_date(2026, 4, 31), datetime(2026, 4, 30))

    def test_get_period_bounds_by_offset(self):
        # Before salary day
        base_date = datetime(2026, 7, 15)
        start, end = get_period_bounds_by_offset(base_date, 25, 0)
        self.assertEqual(start, datetime(2026, 6, 25))
        self.assertEqual(end, datetime(2026, 7, 24))

        # On salary day
        base_date2 = datetime(2026, 7, 25)
        start2, end2 = get_period_bounds_by_offset(base_date2, 25, 0)
        self.assertEqual(start2, datetime(2026, 7, 25))
        self.assertEqual(end2, datetime(2026, 8, 24))

        # Offset previous period
        start3, end3 = get_period_bounds_by_offset(base_date, 25, -1)
        self.assertEqual(start3, datetime(2026, 5, 25))
        self.assertEqual(end3, datetime(2026, 6, 24))

if __name__ == '__main__':
    unittest.main()
