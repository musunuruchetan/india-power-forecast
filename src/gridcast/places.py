"""The states that are forecast, and the cities whose weather stands for each one."""

# ruff: noqa: E501

# State: ((city, latitude, longitude), ...). Large cities, spread out where the state is large.
CITIES = {
    "Maharashtra": (("Mumbai", 19.08, 72.88), ("Pune", 18.52, 73.86), ("Nagpur", 21.15, 79.09)),
    "Gujarat": (("Ahmedabad", 23.03, 72.58), ("Surat", 21.17, 72.83), ("Rajkot", 22.30, 70.80)),
    "Uttar Pradesh": (
        ("Lucknow", 26.85, 80.95),
        ("Meerut", 28.98, 77.71),
        ("Varanasi", 25.32, 82.97),
    ),
    "Tamil Nadu": (
        ("Chennai", 13.08, 80.27),
        ("Coimbatore", 11.02, 76.96),
        ("Madurai", 9.93, 78.12),
    ),
    "Rajasthan": (("Jaipur", 26.91, 75.79), ("Jodhpur", 26.24, 73.02), ("Kota", 25.21, 75.86)),
    "Madhya Pradesh": (
        ("Indore", 22.72, 75.86),
        ("Bhopal", 23.26, 77.41),
        ("Jabalpur", 23.18, 79.95),
    ),
    "Karnataka": (
        ("Bengaluru", 12.97, 77.59),
        ("Hubballi", 15.36, 75.12),
        ("Kalaburagi", 17.33, 76.83),
    ),
    "Telangana": (("Hyderabad", 17.39, 78.49), ("Warangal", 17.97, 79.59)),
    "Andhra Pradesh": (
        ("Vijayawada", 16.51, 80.65),
        ("Visakhapatnam", 17.69, 83.22),
        ("Tirupati", 13.63, 79.42),
    ),
    "Punjab": (("Ludhiana", 30.90, 75.86), ("Amritsar", 31.63, 74.87)),
    "Haryana": (("Gurugram", 28.46, 77.03), ("Hisar", 29.15, 75.72)),
    "West Bengal": (("Kolkata", 22.57, 88.36), ("Siliguri", 26.73, 88.40)),
    "Delhi": (("Delhi", 28.61, 77.21),),
}
STATES = tuple(CITIES)
