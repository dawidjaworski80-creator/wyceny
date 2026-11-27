import unittest

from validation import is_valid_email, parse_non_negative_float, parse_positive_int


class ValidationTests(unittest.TestCase):
    def test_non_negative_float_accepts_comma_decimal_separator(self):
        self.assertEqual(parse_non_negative_float("12,5"), 12.5)

    def test_non_negative_float_rejects_negative_and_non_finite_values(self):
        with self.assertRaises(ValueError):
            parse_non_negative_float("-1")
        with self.assertRaises(ValueError):
            parse_non_negative_float("nan")

    def test_positive_integer_rejects_zero_and_negative_values(self):
        self.assertEqual(parse_positive_int("3"), 3)
        with self.assertRaises(ValueError):
            parse_positive_int("0")
        with self.assertRaises(ValueError):
            parse_positive_int("-2")

    def test_email_validation(self):
        self.assertTrue(is_valid_email(""))
        self.assertTrue(is_valid_email("person@example.com"))
        self.assertFalse(is_valid_email("person example.com"))
        self.assertFalse(is_valid_email("person@example.com extra"))


if __name__ == "__main__":
    unittest.main()
