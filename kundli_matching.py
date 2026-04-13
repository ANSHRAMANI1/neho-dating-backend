import requests
import json

# ---------------------------------------------------------------------------
# Kundli matching (Ashta Koota) implementation
# ---------------------------------------------------------------------------

# NOTE: This is a pragmatic engineering implementation of the 8-koota system.
# It uses standard but slightly simplified rules so that it is easy to
# understand and extend. If you want 100% traditional accuracy, you can
# replace the scoring tables with ones from your preferred astrologer.

# boy_kundli_data =  {
#         "kp_ruling_planets": {
#             "moon_sign_lord": "Jupiter",
#             "moon_star_lord": "Venus",
#             "moon_sub_lord": "JUPITER",
#             "asc_sign_lord": "Venus",
#             "asc_star_lord": "Rahu",
#             "asc_sub_lord": "Venus",
#             "day_lord": "Moon"
#         },
#         "kp_planet": [
#             {
#                 "sub": 147,
#                 "cusp": 11,
#                 "planet_name": "SUN",
#                 "sign": 8,
#                 "sign_name": "Scorpio",
#                 "sign_lord_name": "Ma",
#                 "planet": 0,
#                 "star": 16,
#                 "star_name": "Vishakha",
#                 "star_lord": 5,
#                 "star_lord_name": "Ju",
#                 "sub_lord": 4,
#                 "sub_lord_name": "Ma"
#             },
#             {
#                 "sub": 71,
#                 "cusp": 8,
#                 "planet_name": "MOON",
#                 "sign": 4,
#                 "sign_name": "Cancer",
#                 "sign_lord_name": "Mo",
#                 "planet": 1,
#                 "star": 8,
#                 "star_name": "Pushya",
#                 "star_lord": 6,
#                 "star_lord_name": "Sa",
#                 "sub_lord": 1,
#                 "sub_lord_name": "Mo"
#             },
#             {
#                 "sub": 115,
#                 "cusp": 10,
#                 "planet_name": "MARS",
#                 "sign": 6,
#                 "sign_name": "Virgo",
#                 "sign_lord_name": "Me",
#                 "planet": 4,
#                 "star": 13,
#                 "star_name": "Hasta",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 5,
#                 "sub_lord_name": "Ju"
#             },
#             {
#                 "sub": 58,
#                 "cusp": 8,
#                 "planet_name": "RAHU",
#                 "sign": 3,
#                 "sign_name": "Gemini",
#                 "sign_lord_name": "Me",
#                 "planet": 7,
#                 "star": 7,
#                 "star_name": "Punarvasu",
#                 "star_lord": 5,
#                 "star_lord_name": "Ju",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me"
#             },
#             {
#                 "sub": 31,
#                 "cusp": 6,
#                 "planet_name": "JUPITER",
#                 "sign": 2,
#                 "sign_name": "Taurus",
#                 "sign_lord_name": "Ve",
#                 "planet": 5,
#                 "star": 4,
#                 "star_name": "Rohini",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 7,
#                 "sub_lord_name": "Ra"
#             },
#             {
#                 "sub": 25,
#                 "cusp": 6,
#                 "planet_name": "SATURN",
#                 "sign": 2,
#                 "sign_name": "Taurus",
#                 "sign_lord_name": "Ve",
#                 "planet": 6,
#                 "star": 3,
#                 "star_name": "Krittika",
#                 "star_lord": 0,
#                 "star_lord_name": "Su",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa"
#             },
#             {
#                 "sub": 132,
#                 "cusp": 11,
#                 "planet_name": "MERCURY",
#                 "sign": 7,
#                 "sign_name": "Libra",
#                 "sign_lord_name": "Ve",
#                 "planet": 2,
#                 "star": 15,
#                 "star_name": "Swati",
#                 "star_lord": 7,
#                 "star_lord_name": "Ra",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa"
#             },
#             {
#                 "sub": 183,
#                 "cusp": 2,
#                 "planet_name": "KETU",
#                 "sign": 9,
#                 "sign_name": "Sagittarius",
#                 "sign_lord_name": "Ju",
#                 "planet": 8,
#                 "star": 20,
#                 "star_name": "Purva Ashadha",
#                 "star_lord": 3,
#                 "star_lord_name": "Ve",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me"
#             },
#             {
#                 "sub": 174,
#                 "cusp": 1,
#                 "planet_name": "VENUS",
#                 "sign": 9,
#                 "sign_name": "Sagittarius",
#                 "sign_lord_name": "Ju",
#                 "planet": 3,
#                 "star": 19,
#                 "star_name": "Mula",
#                 "star_lord": 8,
#                 "star_lord_name": "Ke",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa"
#             },
#             {
#                 "sub": 195,
#                 "cusp": 2,
#                 "planet_name": "NEPTUNE",
#                 "sign": 10,
#                 "sign_name": "Capricorn",
#                 "sign_lord_name": "Sa",
#                 "planet": 10,
#                 "star": 22,
#                 "star_name": "Shravana",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 1,
#                 "sub_lord_name": "Mo"
#             },
#             {
#                 "sub": 203,
#                 "cusp": 3,
#                 "planet_name": "URANUS",
#                 "sign": 10,
#                 "sign_name": "Capricorn",
#                 "sign_lord_name": "Sa",
#                 "planet": 9,
#                 "star": 22,
#                 "star_name": "Shravana",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 0,
#                 "sub_lord_name": "Su"
#             },
#             {
#                 "sub": 158,
#                 "cusp": 11,
#                 "planet_name": "PLUTO",
#                 "sign": 8,
#                 "sign_name": "Scorpio",
#                 "sign_lord_name": "Ma",
#                 "planet": 11,
#                 "star": 18,
#                 "star_name": "Jyeshtha",
#                 "star_lord": 2,
#                 "star_lord_name": "Me",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me"
#             }
#         ],
#         "kp_cusps": [
#             {
#                 "cusp": 1,
#                 "degree": 229.07,
#                 "sign": 8,
#                 "sign_name": "Scorpio",
#                 "sign_lord_name": "Ma",
#                 "sub": 159,
#                 "star": 18,
#                 "star_name": "Jyeshtha",
#                 "star_lord": 2,
#                 "star_lord_name": "Me",
#                 "sub_lord": 8,
#                 "sub_lord_name": "Ke",
#                 "planet": [
#                     "VENUS"
#                 ],
#                 "planet_small": [
#                     "Ve"
#                 ],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 2,
#                 "degree": 259.68,
#                 "sign": 9,
#                 "sign_name": "Sagittarius",
#                 "sign_lord_name": "Ju",
#                 "sub": 180,
#                 "star": 20,
#                 "star_name": "Purva Ashadha",
#                 "star_lord": 3,
#                 "star_lord_name": "Ve",
#                 "sub_lord": 7,
#                 "sub_lord_name": "Ra",
#                 "planet": [
#                     "KETU",
#                     "NEPTUNE"
#                 ],
#                 "planet_small": [
#                     "Ke",
#                     "Ne"
#                 ],
#                 "planet_retro": [
#                     "Ke"
#                 ]
#             },
#             {
#                 "cusp": 3,
#                 "degree": 292.94,
#                 "sign": 10,
#                 "sign_name": "Capricorn",
#                 "sign_lord_name": "Sa",
#                 "sub": 203,
#                 "star": 22,
#                 "star_name": "Shravana",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 0,
#                 "sub_lord_name": "Su",
#                 "planet": [
#                     "URANUS"
#                 ],
#                 "planet_small": [
#                     "Ur"
#                 ],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 4,
#                 "degree": 326.95,
#                 "sign": 11,
#                 "sign_name": "Aquarius",
#                 "sign_lord_name": "Sa",
#                 "sub": 226,
#                 "star": 25,
#                 "star_name": "Purva Bhadrapada",
#                 "star_lord": 5,
#                 "star_lord_name": "Ju",
#                 "sub_lord": 3,
#                 "sub_lord_name": "Ve",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 5,
#                 "degree": 358.13,
#                 "sign": 12,
#                 "sign_name": "Pisces",
#                 "sign_lord_name": "Ju",
#                 "sub": 249,
#                 "star": 27,
#                 "star_name": "Revati",
#                 "star_lord": 2,
#                 "star_lord_name": "Me",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 6,
#                 "degree": 25.03,
#                 "sign": 1,
#                 "sign_name": "Aries",
#                 "sign_lord_name": "Ma",
#                 "sub": 17,
#                 "star": 2,
#                 "star_name": "Bharani",
#                 "star_lord": 3,
#                 "star_lord_name": "Ve",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me",
#                 "planet": [
#                     "JUPITER",
#                     "SATURN"
#                 ],
#                 "planet_small": [
#                     "Ju",
#                     "Sa"
#                 ],
#                 "planet_retro": [
#                     "Ju",
#                     "Sa"
#                 ]
#             },
#             {
#                 "cusp": 7,
#                 "degree": 49.07,
#                 "sign": 2,
#                 "sign_name": "Taurus",
#                 "sign_lord_name": "Ve",
#                 "sub": 34,
#                 "star": 4,
#                 "star_name": "Rohini",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 8,
#                 "degree": 79.68,
#                 "sign": 3,
#                 "sign_name": "Gemini",
#                 "sign_lord_name": "Me",
#                 "sub": 55,
#                 "star": 6,
#                 "star_name": "Aadra",
#                 "star_lord": 7,
#                 "star_lord_name": "Ra",
#                 "sub_lord": 4,
#                 "sub_lord_name": "Ma",
#                 "planet": [
#                     "MOON",
#                     "RAHU"
#                 ],
#                 "planet_small": [
#                     "Mo",
#                     "Ra"
#                 ],
#                 "planet_retro": [
#                     "Ra"
#                 ]
#             },
#             {
#                 "cusp": 9,
#                 "degree": 112.94,
#                 "sign": 4,
#                 "sign_name": "Cancer",
#                 "sign_lord_name": "Mo",
#                 "sub": 79,
#                 "star": 9,
#                 "star_name": "Ashlesha",
#                 "star_lord": 2,
#                 "star_lord_name": "Me",
#                 "sub_lord": 1,
#                 "sub_lord_name": "Mo",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 10,
#                 "degree": 146.95,
#                 "sign": 5,
#                 "sign_name": "Leo",
#                 "sign_lord_name": "Su",
#                 "sub": 102,
#                 "star": 12,
#                 "star_name": "Uttara Phalguni",
#                 "star_lord": 0,
#                 "star_lord_name": "Su",
#                 "sub_lord": 0,
#                 "sub_lord_name": "Su",
#                 "planet": [
#                     "MARS"
#                 ],
#                 "planet_small": [
#                     "Ma"
#                 ],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 11,
#                 "degree": 178.13,
#                 "sign": 6,
#                 "sign_name": "Virgo",
#                 "sign_lord_name": "Me",
#                 "sub": 124,
#                 "star": 14,
#                 "star_name": "Chitra",
#                 "star_lord": 4,
#                 "star_lord_name": "Ma",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa",
#                 "planet": [
#                     "SUN",
#                     "MERCURY",
#                     "PLUTO"
#                 ],
#                 "planet_small": [
#                     "Su",
#                     "Me",
#                     "Pl"
#                 ],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 12,
#                 "degree": 205.03,
#                 "sign": 7,
#                 "sign_name": "Libra",
#                 "sign_lord_name": "Ve",
#                 "sub": 141,
#                 "star": 16,
#                 "star_name": "Vishakha",
#                 "star_lord": 5,
#                 "star_lord_name": "Ju",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             }
#         ],
#         "astro_dtls": {
#             "ascendant": "Scorpio",
#             "ascendant_lord": "Mars",
#             "Varna": "Brahmin",
#             "Vashya": "Jalchar",
#             "Yoni": "Chaga",
#             "Gan": "Dev",
#             "Nadi": "Madhya",
#             "SignLord": "Moon",
#             "sign": "Cancer",
#             "Naksahtra": "Pushya",
#             "NaksahtraLord": "Saturn",
#             "Charan": 3,
#             "Yog": "Shukla",
#             "Karan": "Vanij",
#             "Tithi": "KrishnaShashthi",
#             "yunja": "Madhya",
#             "tatva": "Water",
#             "name_alphabet": "Ho",
#             "paya": "Silver"
#         },
#         "birth_dtls": {
#             "year": 2000,
#             "month": 11,
#             "day": 17,
#             "hour": 8,
#             "minute": 20,
#             "latitude": 23.03,
#             "longitude": 72.59,
#             "timezone": 5.5,
#             "place": "Ahmedabad, Gujarat, India",
#             "gender": "Male",
#             "name": "User",
#             "seconds": 12,
#             "sunrise": "6:55:4",
#             "sunset": "17:54:37",
#             "ayanamsha": 23.86935
#         },
#         "karak": [
#             {
#                 "planet_name": "SUN",
#                 "char_karak": "Dara Karak",
#                 "sthir_karak": "Gnati Karak"
#             },
#             {
#                 "planet_name": "MOON",
#                 "char_karak": "Gnati Karak",
#                 "sthir_karak": "Putra Karak"
#             },
#             {
#                 "planet_name": "MERCURY",
#                 "char_karak": "Amatya Karak",
#                 "sthir_karak": "Matru Karak"
#             },
#             {
#                 "planet_name": "VENUS",
#                 "char_karak": "Putra Karak",
#                 "sthir_karak": "Bhratru Karak"
#             },
#             {
#                 "planet_name": "MARS",
#                 "char_karak": "Bhratru Karak",
#                 "sthir_karak": "Amatya Karak"
#             },
#             {
#                 "planet_name": "JUPITER",
#                 "char_karak": "Atma Karak",
#                 "sthir_karak": "Atma Karak"
#             },
#             {
#                 "planet_name": "SATURN",
#                 "char_karak": None,
#                 "sthir_karak": None
#             },
#             {
#                 "planet_name": "RAHU",
#                 "char_karak": "Matru Karak",
#                 "sthir_karak": "Dara Karak"
#             },
#             {
#                 "planet_name": "KETU",
#                 "char_karak": None,
#                 "sthir_karak": None
#             },
#             {
#                 "planet_name": "URANUS",
#                 "char_karak": None,
#                 "sthir_karak": None
#             }
#         ],
#         "major_dasha_dtls": [
#             {
#                 "planet_num": 6,
#                 "planet": "SATURN",
#                 "start": "Birth",
#                 "end": "30-08-2008",
#                 "is_birth_dasha": True
#             },
#             {
#                 "planet_num": 2,
#                 "planet": "MERCURY",
#                 "start": "30-08-2008",
#                 "end": "31-08-2025",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 8,
#                 "planet": "KETU",
#                 "start": "31-08-2025",
#                 "end": "30-08-2032",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 3,
#                 "planet": "VENUS",
#                 "start": "30-08-2032",
#                 "end": "30-08-2052",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 0,
#                 "planet": "SUN",
#                 "start": "30-08-2052",
#                 "end": "31-08-2058",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 1,
#                 "planet": "MOON",
#                 "start": "31-08-2058",
#                 "end": "30-08-2068",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 4,
#                 "planet": "MARS",
#                 "start": "30-08-2068",
#                 "end": "31-08-2075",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 7,
#                 "planet": "RAHU",
#                 "start": "31-08-2075",
#                 "end": "31-08-2093",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 5,
#                 "planet": "JUPITER",
#                 "start": "31-08-2093",
#                 "end": "01-09-2109",
#                 "is_birth_dasha": False
#             }
#         ],
#         "planet_ext_dtls": [
#             {
#                 "id": 12,
#                 "name": "Ascendant",
#                 "fullDegree": 19.06,
#                 "normDegree": 19.060715384949106,
#                 "speed": 0,
#                 "isRetro": False,
#                 "sign": "Scorpio",
#                 "signLord": "Mars",
#                 "nakshatra": "Jyeshtha",
#                 "nakshatra_pad": 1,
#                 "nakshatraLord": "Mercury",
#                 "house": 1,
#                 "is_planet_set": False,
#                 "planet_awastha": "--"
#             },
#             {
#                 "id": 0,
#                 "name": "SUN",
#                 "house": 1,
#                 "fullDegree": 1.19,
#                 "normDegree": 1.1941004903043506,
#                 "speed": 1.01,
#                 "isRetro": "False",
#                 "sign": "Scorpio",
#                 "signLord": "Mars",
#                 "nakshatra": "Vishakha",
#                 "nakshatraLord": "Jupiter",
#                 "nakshatra_pad": 4,
#                 "status": "FRIENDLY",
#                 "is_planet_set": False,
#                 "planet_awastha": "Mrita",
#                 "relation": ""
#             },
#             {
#                 "id": 1,
#                 "name": "MOON",
#                 "house": 9,
#                 "fullDegree": 11.2,
#                 "normDegree": 11.203499032588866,
#                 "speed": 14.25,
#                 "isRetro": "False",
#                 "sign": "Cancer",
#                 "signLord": "Moon",
#                 "nakshatra": "Pushya",
#                 "nakshatraLord": "Saturn",
#                 "nakshatra_pad": 3,
#                 "status": "MOOLTRIKONA",
#                 "is_planet_set": False,
#                 "planet_awastha": "Vriddha",
#                 "relation": "Owned"
#             },
#             {
#                 "id": 2,
#                 "name": "MERCURY",
#                 "house": 12,
#                 "fullDegree": 12.14,
#                 "normDegree": 12.13625816330537,
#                 "speed": 1.16,
#                 "isRetro": "False",
#                 "sign": "Libra",
#                 "signLord": "Venus",
#                 "nakshatra": "Swati",
#                 "nakshatraLord": "Rahu",
#                 "nakshatra_pad": 2,
#                 "status": "FRIENDLY",
#                 "is_planet_set": False,
#                 "planet_awastha": "Yuva",
#                 "relation": ""
#             },
#             {
#                 "id": 3,
#                 "name": "VENUS",
#                 "house": 2,
#                 "fullDegree": 10.96,
#                 "normDegree": 10.958696785943602,
#                 "speed": 1.2,
#                 "isRetro": "False",
#                 "sign": "Sagittarius",
#                 "signLord": "Jupiter",
#                 "nakshatra": "Mula",
#                 "nakshatraLord": "Ketu",
#                 "nakshatra_pad": 4,
#                 "status": "ENEMY",
#                 "is_planet_set": False,
#                 "planet_awastha": "Kumara",
#                 "relation": ""
#             },
#             {
#                 "id": 4,
#                 "name": "MARS",
#                 "house": 11,
#                 "fullDegree": 14.14,
#                 "normDegree": 14.140533310172174,
#                 "speed": 0.61,
#                 "isRetro": "False",
#                 "sign": "Virgo",
#                 "signLord": "Mercury",
#                 "nakshatra": "Hasta",
#                 "nakshatraLord": "Moon",
#                 "nakshatra_pad": 2,
#                 "status": "ENEMY",
#                 "is_planet_set": False,
#                 "planet_awastha": "Yuva",
#                 "relation": ""
#             },
#             {
#                 "id": 5,
#                 "name": "JUPITER",
#                 "house": 7,
#                 "fullDegree": 13.76,
#                 "normDegree": 13.763151380166207,
#                 "speed": -0.13,
#                 "isRetro": "True",
#                 "sign": "Taurus",
#                 "signLord": "Venus",
#                 "nakshatra": "Rohini",
#                 "nakshatraLord": "Moon",
#                 "nakshatra_pad": 2,
#                 "status": "ENEMY",
#                 "is_planet_set": False,
#                 "planet_awastha": "Yuva",
#                 "relation": ""
#             },
#             {
#                 "id": 6,
#                 "name": "SATURN",
#                 "house": 7,
#                 "fullDegree": 3.82,
#                 "normDegree": 3.822619202580775,
#                 "speed": -0.08,
#                 "isRetro": "True",
#                 "sign": "Taurus",
#                 "signLord": "Venus",
#                 "nakshatra": "Krittika",
#                 "nakshatraLord": "Sun",
#                 "nakshatra_pad": 3,
#                 "status": "FRIENDLY",
#                 "is_planet_set": False,
#                 "planet_awastha": "Mrita",
#                 "relation": ""
#             },
#             {
#                 "id": 7,
#                 "name": "RAHU",
#                 "house": 8,
#                 "fullDegree": 24.2,
#                 "normDegree": 24.197228020731046,
#                 "speed": -0.05,
#                 "isRetro": "True",
#                 "sign": "Gemini",
#                 "signLord": "Mercury",
#                 "nakshatra": "Punarvasu",
#                 "nakshatraLord": "Jupiter",
#                 "nakshatra_pad": 2,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Mrita",
#                 "relation": "Exalted"
#             },
#             {
#                 "id": 8,
#                 "name": "KETU",
#                 "house": 2,
#                 "fullDegree": 24.2,
#                 "normDegree": 24.197228020731018,
#                 "speed": -0.05,
#                 "isRetro": "True",
#                 "sign": "Sagittarius",
#                 "signLord": "Jupiter",
#                 "nakshatra": "Purva Ashadha",
#                 "nakshatraLord": "Venus",
#                 "nakshatra_pad": 4,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Mrita",
#                 "relation": "Exalted"
#             },
#             {
#                 "id": 9,
#                 "name": "NEPTUNE",
#                 "house": 3,
#                 "fullDegree": 10.22,
#                 "normDegree": 10.221387275813072,
#                 "speed": 0.02,
#                 "isRetro": "False",
#                 "sign": "Capricorn",
#                 "signLord": "Saturn",
#                 "nakshatra": "Shravana",
#                 "nakshatraLord": "Moon",
#                 "nakshatra_pad": 1,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Vriddha",
#                 "relation": ""
#             },
#             {
#                 "id": 10,
#                 "name": "URANUS",
#                 "house": 3,
#                 "fullDegree": 23.23,
#                 "normDegree": 23.227400554438702,
#                 "speed": 0.02,
#                 "isRetro": "False",
#                 "sign": "Capricorn",
#                 "signLord": "Saturn",
#                 "nakshatra": "Shravana",
#                 "nakshatraLord": "Moon",
#                 "nakshatra_pad": 4,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Kumara",
#                 "relation": ""
#             },
#             {
#                 "id": 11,
#                 "name": "PLUTO",
#                 "house": 1,
#                 "fullDegree": 18.2,
#                 "normDegree": 18.202243851254195,
#                 "speed": 0.04,
#                 "isRetro": "False",
#                 "sign": "Scorpio",
#                 "signLord": "Mars",
#                 "nakshatra": "Jyeshtha",
#                 "nakshatraLord": "Mercury",
#                 "nakshatra_pad": 1,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Kumara",
#                 "relation": ""
#             }
#         ],
#         "all_mahadasha": [
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "SA-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "Birth",
#                         "end": "04-Mar-2002"
#                     },
#                     {
#                         "planet_sequence": "SA-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "04-Mar-2002",
#                         "end": "13-Apr-2003"
#                     },
#                     {
#                         "planet_sequence": "SA-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "13-Apr-2003",
#                         "end": "17-Feb-2006"
#                     },
#                     {
#                         "planet_sequence": "SA-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "17-Feb-2006",
#                         "end": "30-Aug-2008"
#                     }
#                 ],
#                 "planet": "SATURN",
#                 "start": "Birth",
#                 "end": "30-Aug-2008"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "ME-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "30-Aug-2008",
#                         "end": "27-Jan-2011"
#                     },
#                     {
#                         "planet_sequence": "ME-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "27-Jan-2011",
#                         "end": "24-Jan-2012"
#                     },
#                     {
#                         "planet_sequence": "ME-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "24-Jan-2012",
#                         "end": "24-Nov-2014"
#                     },
#                     {
#                         "planet_sequence": "ME-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "24-Nov-2014",
#                         "end": "30-Sep-2015"
#                     },
#                     {
#                         "planet_sequence": "ME-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "30-Sep-2015",
#                         "end": "01-Mar-2017"
#                     },
#                     {
#                         "planet_sequence": "ME-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "01-Mar-2017",
#                         "end": "26-Feb-2018"
#                     },
#                     {
#                         "planet_sequence": "ME-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "26-Feb-2018",
#                         "end": "14-Sep-2020"
#                     },
#                     {
#                         "planet_sequence": "ME-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "14-Sep-2020",
#                         "end": "21-Dec-2022"
#                     },
#                     {
#                         "planet_sequence": "ME-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "21-Dec-2022",
#                         "end": "30-Aug-2025"
#                     }
#                 ],
#                 "planet": "MERCURY",
#                 "start": "30-Aug-2008",
#                 "end": "30-Aug-2025"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "KE-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "30-Aug-2025",
#                         "end": "26-Jan-2026"
#                     },
#                     {
#                         "planet_sequence": "KE-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "26-Jan-2026",
#                         "end": "28-Mar-2027"
#                     },
#                     {
#                         "planet_sequence": "KE-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "28-Mar-2027",
#                         "end": "03-Aug-2027"
#                     },
#                     {
#                         "planet_sequence": "KE-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "03-Aug-2027",
#                         "end": "03-Mar-2028"
#                     },
#                     {
#                         "planet_sequence": "KE-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "03-Mar-2028",
#                         "end": "31-Jul-2028"
#                     },
#                     {
#                         "planet_sequence": "KE-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "31-Jul-2028",
#                         "end": "18-Aug-2029"
#                     },
#                     {
#                         "planet_sequence": "KE-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "18-Aug-2029",
#                         "end": "25-Jul-2030"
#                     },
#                     {
#                         "planet_sequence": "KE-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "25-Jul-2030",
#                         "end": "03-Sep-2031"
#                     },
#                     {
#                         "planet_sequence": "KE-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "03-Sep-2031",
#                         "end": "30-Aug-2032"
#                     }
#                 ],
#                 "planet": "KETU",
#                 "start": "30-Aug-2025",
#                 "end": "30-Aug-2032"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "VE-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "30-Aug-2032",
#                         "end": "30-Dec-2035"
#                     },
#                     {
#                         "planet_sequence": "VE-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "30-Dec-2035",
#                         "end": "30-Dec-2036"
#                     },
#                     {
#                         "planet_sequence": "VE-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "30-Dec-2036",
#                         "end": "30-Aug-2038"
#                     },
#                     {
#                         "planet_sequence": "VE-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "30-Aug-2038",
#                         "end": "31-Oct-2039"
#                     },
#                     {
#                         "planet_sequence": "VE-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "31-Oct-2039",
#                         "end": "30-Oct-2042"
#                     },
#                     {
#                         "planet_sequence": "VE-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "30-Oct-2042",
#                         "end": "30-Jun-2045"
#                     },
#                     {
#                         "planet_sequence": "VE-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "30-Jun-2045",
#                         "end": "30-Aug-2048"
#                     },
#                     {
#                         "planet_sequence": "VE-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "30-Aug-2048",
#                         "end": "01-Jul-2051"
#                     },
#                     {
#                         "planet_sequence": "VE-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "01-Jul-2051",
#                         "end": "30-Aug-2052"
#                     }
#                 ],
#                 "planet": "VENUS",
#                 "start": "30-Aug-2032",
#                 "end": "30-Aug-2052"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "SU-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "30-Aug-2052",
#                         "end": "18-Dec-2052"
#                     },
#                     {
#                         "planet_sequence": "SU-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "18-Dec-2052",
#                         "end": "18-Jun-2053"
#                     },
#                     {
#                         "planet_sequence": "SU-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "18-Jun-2053",
#                         "end": "24-Oct-2053"
#                     },
#                     {
#                         "planet_sequence": "SU-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "24-Oct-2053",
#                         "end": "18-Sep-2054"
#                     },
#                     {
#                         "planet_sequence": "SU-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "18-Sep-2054",
#                         "end": "07-Jul-2055"
#                     },
#                     {
#                         "planet_sequence": "SU-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "07-Jul-2055",
#                         "end": "18-Jun-2056"
#                     },
#                     {
#                         "planet_sequence": "SU-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "18-Jun-2056",
#                         "end": "24-Apr-2057"
#                     },
#                     {
#                         "planet_sequence": "SU-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "24-Apr-2057",
#                         "end": "30-Aug-2057"
#                     },
#                     {
#                         "planet_sequence": "SU-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "30-Aug-2057",
#                         "end": "30-Aug-2058"
#                     }
#                 ],
#                 "planet": "SUN",
#                 "start": "30-Aug-2052",
#                 "end": "30-Aug-2058"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "MO-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "30-Aug-2058",
#                         "end": "01-Jul-2059"
#                     },
#                     {
#                         "planet_sequence": "MO-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "01-Jul-2059",
#                         "end": "30-Jan-2060"
#                     },
#                     {
#                         "planet_sequence": "MO-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "30-Jan-2060",
#                         "end": "31-Jul-2061"
#                     },
#                     {
#                         "planet_sequence": "MO-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "31-Jul-2061",
#                         "end": "30-Nov-2062"
#                     },
#                     {
#                         "planet_sequence": "MO-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "30-Nov-2062",
#                         "end": "30-Jun-2064"
#                     },
#                     {
#                         "planet_sequence": "MO-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "30-Jun-2064",
#                         "end": "30-Nov-2065"
#                     },
#                     {
#                         "planet_sequence": "MO-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "30-Nov-2065",
#                         "end": "01-Jul-2066"
#                     },
#                     {
#                         "planet_sequence": "MO-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "01-Jul-2066",
#                         "end": "29-Feb-2068"
#                     },
#                     {
#                         "planet_sequence": "MO-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "29-Feb-2068",
#                         "end": "30-Aug-2068"
#                     }
#                 ],
#                 "planet": "MOON",
#                 "start": "30-Aug-2058",
#                 "end": "30-Aug-2068"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "MA-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "30-Aug-2068",
#                         "end": "26-Jan-2069"
#                     },
#                     {
#                         "planet_sequence": "MA-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "26-Jan-2069",
#                         "end": "14-Feb-2070"
#                     },
#                     {
#                         "planet_sequence": "MA-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "14-Feb-2070",
#                         "end": "21-Jan-2071"
#                     },
#                     {
#                         "planet_sequence": "MA-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "21-Jan-2071",
#                         "end": "29-Feb-2072"
#                     },
#                     {
#                         "planet_sequence": "MA-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "29-Feb-2072",
#                         "end": "26-Feb-2073"
#                     },
#                     {
#                         "planet_sequence": "MA-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "26-Feb-2073",
#                         "end": "25-Jul-2073"
#                     },
#                     {
#                         "planet_sequence": "MA-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "25-Jul-2073",
#                         "end": "24-Sep-2074"
#                     },
#                     {
#                         "planet_sequence": "MA-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "24-Sep-2074",
#                         "end": "30-Jan-2075"
#                     },
#                     {
#                         "planet_sequence": "MA-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "30-Jan-2075",
#                         "end": "31-Aug-2075"
#                     }
#                 ],
#                 "planet": "MARS",
#                 "start": "30-Aug-2068",
#                 "end": "31-Aug-2075"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "RA-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "31-Aug-2075",
#                         "end": "13-May-2078"
#                     },
#                     {
#                         "planet_sequence": "RA-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "13-May-2078",
#                         "end": "06-Oct-2080"
#                     },
#                     {
#                         "planet_sequence": "RA-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "06-Oct-2080",
#                         "end": "12-Aug-2083"
#                     },
#                     {
#                         "planet_sequence": "RA-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "12-Aug-2083",
#                         "end": "01-Mar-2086"
#                     },
#                     {
#                         "planet_sequence": "RA-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "01-Mar-2086",
#                         "end": "19-Mar-2087"
#                     },
#                     {
#                         "planet_sequence": "RA-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "19-Mar-2087",
#                         "end": "19-Mar-2090"
#                     },
#                     {
#                         "planet_sequence": "RA-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "19-Mar-2090",
#                         "end": "11-Feb-2091"
#                     },
#                     {
#                         "planet_sequence": "RA-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "11-Feb-2091",
#                         "end": "12-Aug-2092"
#                     },
#                     {
#                         "planet_sequence": "RA-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "12-Aug-2092",
#                         "end": "30-Aug-2093"
#                     }
#                 ],
#                 "planet": "RAHU",
#                 "start": "31-Aug-2075",
#                 "end": "30-Aug-2093"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "JU-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "30-Aug-2093",
#                         "end": "18-Oct-2095"
#                     },
#                     {
#                         "planet_sequence": "JU-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "18-Oct-2095",
#                         "end": "01-May-2098"
#                     },
#                     {
#                         "planet_sequence": "JU-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "01-May-2098",
#                         "end": "07-Aug-2100"
#                     },
#                     {
#                         "planet_sequence": "JU-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "07-Aug-2100",
#                         "end": "14-Jul-2101"
#                     },
#                     {
#                         "planet_sequence": "JU-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "14-Jul-2101",
#                         "end": "14-Mar-2104"
#                     },
#                     {
#                         "planet_sequence": "JU-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "14-Mar-2104",
#                         "end": "31-Dec-2104"
#                     },
#                     {
#                         "planet_sequence": "JU-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "31-Dec-2104",
#                         "end": "02-May-2106"
#                     },
#                     {
#                         "planet_sequence": "JU-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "02-May-2106",
#                         "end": "08-Apr-2107"
#                     },
#                     {
#                         "planet_sequence": "JU-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "08-Apr-2107",
#                         "end": "31-Aug-2109"
#                     }
#                 ],
#                 "planet": "JUPITER",
#                 "start": "30-Aug-2093",
#                 "end": "31-Aug-2109"
#             }
#         ],
#         "gemstone_recommendation": {
#             "astromall_gemstone_list": [
#                 {
#                     "sub_category_id": 334,
#                     "name": "Yellow Sapphire",
#                     "sub_category_name": "Pukhraj (Good Health)",
#                     "image": "https://aws.astrotalk.com/images/f27c9b1b-94a9-424a-9f03-b8c22ed5cfb0.jpg",
#                     "product_type_id": 98
#                 },
#                 {
#                     "sub_category_id": 7,
#                     "name": "Red Coral",
#                     "sub_category_name": "Moonga (Confidence)",
#                     "image": "https://aws.astrotalk.com/images/d5ff6b3b-fbf1-4e40-ba99-9a9698f19847.jpg",
#                     "product_type_id": 98
#                 },
#                 {
#                     "sub_category_id": 8,
#                     "name": "Pearl",
#                     "sub_category_name": "Pearl (Calmness)",
#                     "image": "https://aws.astrotalk.com/images/2e788b29-70f0-41c4-9c07-dccde2dac06c.jpg",
#                     "product_type_id": 3
#                 }
#             ]
#         }
#     }
#
# girl_kundli_data = {
#         "kp_ruling_planets": {
#             "moon_sign_lord": "Jupiter",
#             "moon_star_lord": "Venus",
#             "moon_sub_lord": "SATURN",
#             "asc_sign_lord": "Mars",
#             "asc_star_lord": "Mercury",
#             "asc_sub_lord": "Saturn",
#             "day_lord": "Moon"
#         },
#         "kp_planet": [
#             {
#                 "sub": 87,
#                 "cusp": 10,
#                 "planet_name": "SUN",
#                 "sign": 5,
#                 "sign_name": "Leo",
#                 "sign_lord_name": "Su",
#                 "planet": 0,
#                 "star": 10,
#                 "star_name": "Magha",
#                 "star_lord": 8,
#                 "star_lord_name": "Ke",
#                 "sub_lord": 1,
#                 "sub_lord_name": "Mo"
#             },
#             {
#                 "sub": 81,
#                 "cusp": 10,
#                 "planet_name": "MOON",
#                 "sign": 4,
#                 "sign_name": "Cancer",
#                 "sign_lord_name": "Mo",
#                 "planet": 1,
#                 "star": 9,
#                 "star_name": "Ashlesha",
#                 "star_lord": 2,
#                 "star_lord_name": "Me",
#                 "sub_lord": 7,
#                 "sub_lord_name": "Ra"
#             },
#             {
#                 "sub": 67,
#                 "cusp": 9,
#                 "planet_name": "MARS",
#                 "sign": 4,
#                 "sign_name": "Cancer",
#                 "sign_lord_name": "Mo",
#                 "planet": 4,
#                 "star": 8,
#                 "star_name": "Pushya",
#                 "star_lord": 6,
#                 "star_lord_name": "Sa",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me"
#             },
#             {
#                 "sub": 90,
#                 "cusp": 10,
#                 "planet_name": "RAHU",
#                 "sign": 5,
#                 "sign_name": "Leo",
#                 "sign_lord_name": "Su",
#                 "planet": 7,
#                 "star": 10,
#                 "star_name": "Magha",
#                 "star_lord": 8,
#                 "star_lord_name": "Ke",
#                 "sub_lord": 5,
#                 "sub_lord_name": "Ju"
#             },
#             {
#                 "sub": 231,
#                 "cusp": 5,
#                 "planet_name": "JUPITER",
#                 "sign": 12,
#                 "sign_name": "Pisces",
#                 "sign_lord_name": "Ju",
#                 "planet": 5,
#                 "star": 25,
#                 "star_name": "Purva Bhadrapada",
#                 "star_lord": 5,
#                 "star_lord_name": "Ju",
#                 "sub_lord": 7,
#                 "sub_lord_name": "Ra"
#             },
#             {
#                 "sub": 8,
#                 "cusp": 1,
#                 "planet_name": "SATURN",
#                 "sign": 1,
#                 "sign_name": "Aries",
#                 "sign_lord_name": "Ma",
#                 "planet": 6,
#                 "star": 1,
#                 "star_name": "Ashwini",
#                 "star_lord": 8,
#                 "star_lord_name": "Ke",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa"
#             },
#             {
#                 "sub": 79,
#                 "cusp": 10,
#                 "planet_name": "MERCURY",
#                 "sign": 4,
#                 "sign_name": "Cancer",
#                 "sign_lord_name": "Mo",
#                 "planet": 2,
#                 "star": 9,
#                 "star_name": "Ashlesha",
#                 "star_lord": 2,
#                 "star_lord_name": "Me",
#                 "sub_lord": 1,
#                 "sub_lord_name": "Mo"
#             },
#             {
#                 "sub": 213,
#                 "cusp": 4,
#                 "planet_name": "KETU",
#                 "sign": 11,
#                 "sign_name": "Aquarius",
#                 "sign_lord_name": "Sa",
#                 "planet": 8,
#                 "star": 24,
#                 "star_name": "Shatabhisha",
#                 "star_lord": 7,
#                 "star_lord_name": "Ra",
#                 "sub_lord": 7,
#                 "sub_lord_name": "Ra"
#             },
#             {
#                 "sub": 74,
#                 "cusp": 10,
#                 "planet_name": "VENUS",
#                 "sign": 4,
#                 "sign_name": "Cancer",
#                 "sign_lord_name": "Mo",
#                 "planet": 3,
#                 "star": 8,
#                 "star_name": "Pushya",
#                 "star_lord": 6,
#                 "star_lord_name": "Sa",
#                 "sub_lord": 5,
#                 "sub_lord_name": "Ju"
#             },
#             {
#                 "sub": 192,
#                 "cusp": 3,
#                 "planet_name": "NEPTUNE",
#                 "sign": 10,
#                 "sign_name": "Capricorn",
#                 "sign_lord_name": "Sa",
#                 "planet": 10,
#                 "star": 21,
#                 "star_name": "Uttara Ashadha",
#                 "star_lord": 0,
#                 "star_lord_name": "Su",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me"
#             },
#             {
#                 "sub": 199,
#                 "cusp": 4,
#                 "planet_name": "URANUS",
#                 "sign": 10,
#                 "sign_name": "Capricorn",
#                 "sign_lord_name": "Sa",
#                 "planet": 9,
#                 "star": 22,
#                 "star_name": "Shravana",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa"
#             },
#             {
#                 "sub": 154,
#                 "cusp": 2,
#                 "planet_name": "PLUTO",
#                 "sign": 8,
#                 "sign_name": "Scorpio",
#                 "sign_lord_name": "Ma",
#                 "planet": 11,
#                 "star": 17,
#                 "star_name": "Anuradha",
#                 "star_lord": 6,
#                 "star_lord_name": "Sa",
#                 "sub_lord": 1,
#                 "sub_lord_name": "Mo"
#             }
#         ],
#         "kp_cusps": [
#             {
#                 "cusp": 1,
#                 "degree": 190.45,
#                 "sign": 7,
#                 "sign_name": "Libra",
#                 "sign_lord_name": "Ve",
#                 "sub": 132,
#                 "star": 15,
#                 "star_name": "Swati",
#                 "star_lord": 7,
#                 "star_lord_name": "Ra",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa",
#                 "planet": [
#                     "SATURN"
#                 ],
#                 "planet_small": [
#                     "Sa"
#                 ],
#                 "planet_retro": [
#                     "Sa"
#                 ]
#             },
#             {
#                 "cusp": 2,
#                 "degree": 219.74,
#                 "sign": 8,
#                 "sign_name": "Scorpio",
#                 "sign_lord_name": "Ma",
#                 "sub": 152,
#                 "star": 17,
#                 "star_name": "Anuradha",
#                 "star_lord": 6,
#                 "star_lord_name": "Sa",
#                 "sub_lord": 3,
#                 "sub_lord_name": "Ve",
#                 "planet": [
#                     "PLUTO"
#                 ],
#                 "planet_small": [
#                     "Pl"
#                 ],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 3,
#                 "degree": 249.48,
#                 "sign": 9,
#                 "sign_name": "Sagittarius",
#                 "sign_lord_name": "Ju",
#                 "sub": 174,
#                 "star": 19,
#                 "star_name": "Mula",
#                 "star_lord": 8,
#                 "star_lord_name": "Ke",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa",
#                 "planet": [
#                     "NEPTUNE"
#                 ],
#                 "planet_small": [
#                     "Ne"
#                 ],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 4,
#                 "degree": 280.16,
#                 "sign": 10,
#                 "sign_name": "Capricorn",
#                 "sign_lord_name": "Sa",
#                 "sub": 195,
#                 "star": 22,
#                 "star_name": "Shravana",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 1,
#                 "sub_lord_name": "Mo",
#                 "planet": [
#                     "KETU",
#                     "URANUS"
#                 ],
#                 "planet_small": [
#                     "Ke",
#                     "Ur"
#                 ],
#                 "planet_retro": [
#                     "Ke"
#                 ]
#             },
#             {
#                 "cusp": 5,
#                 "degree": 311.71,
#                 "sign": 11,
#                 "sign_name": "Aquarius",
#                 "sign_lord_name": "Sa",
#                 "sub": 215,
#                 "star": 24,
#                 "star_name": "Shatabhisha",
#                 "star_lord": 7,
#                 "star_lord_name": "Ra",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa",
#                 "planet": [
#                     "JUPITER"
#                 ],
#                 "planet_small": [
#                     "Ju"
#                 ],
#                 "planet_retro": [
#                     "Ju"
#                 ]
#             },
#             {
#                 "cusp": 6,
#                 "degree": 342.45,
#                 "sign": 12,
#                 "sign_name": "Pisces",
#                 "sign_lord_name": "Ju",
#                 "sub": 238,
#                 "star": 26,
#                 "star_name": "Uttara Bhadrapada",
#                 "star_lord": 6,
#                 "star_lord_name": "Sa",
#                 "sub_lord": 4,
#                 "sub_lord_name": "Ma",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 7,
#                 "degree": 10.45,
#                 "sign": 1,
#                 "sign_name": "Aries",
#                 "sign_lord_name": "Ma",
#                 "sub": 8,
#                 "star": 1,
#                 "star_name": "Ashwini",
#                 "star_lord": 8,
#                 "star_lord_name": "Ke",
#                 "sub_lord": 6,
#                 "sub_lord_name": "Sa",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 8,
#                 "degree": 39.74,
#                 "sign": 2,
#                 "sign_name": "Taurus",
#                 "sign_lord_name": "Ve",
#                 "sub": 28,
#                 "star": 3,
#                 "star_name": "Krittika",
#                 "star_lord": 0,
#                 "star_lord_name": "Su",
#                 "sub_lord": 3,
#                 "sub_lord_name": "Ve",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 9,
#                 "degree": 69.48,
#                 "sign": 3,
#                 "sign_name": "Gemini",
#                 "sign_lord_name": "Me",
#                 "sub": 48,
#                 "star": 6,
#                 "star_name": "Aadra",
#                 "star_lord": 7,
#                 "star_lord_name": "Ra",
#                 "sub_lord": 5,
#                 "sub_lord_name": "Ju",
#                 "planet": [
#                     "MARS"
#                 ],
#                 "planet_small": [
#                     "Ma"
#                 ],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 10,
#                 "degree": 100.16,
#                 "sign": 4,
#                 "sign_name": "Cancer",
#                 "sign_lord_name": "Mo",
#                 "sub": 69,
#                 "star": 8,
#                 "star_name": "Pushya",
#                 "star_lord": 6,
#                 "star_lord_name": "Sa",
#                 "sub_lord": 3,
#                 "sub_lord_name": "Ve",
#                 "planet": [
#                     "SUN",
#                     "MOON",
#                     "RAHU",
#                     "MERCURY",
#                     "VENUS"
#                 ],
#                 "planet_small": [
#                     "Su",
#                     "Mo",
#                     "Ra",
#                     "Me",
#                     "Ve"
#                 ],
#                 "planet_retro": [
#                     "Ra",
#                     "Me"
#                 ]
#             },
#             {
#                 "cusp": 11,
#                 "degree": 131.71,
#                 "sign": 5,
#                 "sign_name": "Leo",
#                 "sign_lord_name": "Su",
#                 "sub": 92,
#                 "star": 10,
#                 "star_name": "Magha",
#                 "star_lord": 8,
#                 "star_lord_name": "Ke",
#                 "sub_lord": 2,
#                 "sub_lord_name": "Me",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             },
#             {
#                 "cusp": 12,
#                 "degree": 162.45,
#                 "sign": 6,
#                 "sign_name": "Virgo",
#                 "sign_lord_name": "Me",
#                 "sub": 114,
#                 "star": 13,
#                 "star_name": "Hasta",
#                 "star_lord": 1,
#                 "star_lord_name": "Mo",
#                 "sub_lord": 7,
#                 "sub_lord_name": "Ra",
#                 "planet": [],
#                 "planet_small": [],
#                 "planet_retro": []
#             }
#         ],
#         "astro_dtls": {
#             "ascendant": "Libra",
#             "ascendant_lord": "Venus",
#             "Varna": "Brahmin",
#             "Vashya": "Jalchar",
#             "Yoni": "Marjaar",
#             "Gan": "Rakshasa",
#             "Nadi": "Antya",
#             "SignLord": "Moon",
#             "sign": "Cancer",
#             "Naksahtra": "Ashlesha",
#             "NaksahtraLord": "Mercury",
#             "Charan": 3,
#             "Yog": "Variyan",
#             "Karan": "Chatushpad",
#             "Tithi": "Amavasya",
#             "yunja": "Madhya",
#             "tatva": "Water",
#             "name_alphabet": "De",
#             "paya": "Silver"
#         },
#         "birth_dtls": {
#             "year": 1998,
#             "month": 8,
#             "day": 21,
#             "hour": 10,
#             "minute": 47,
#             "latitude": 18.03,
#             "longitude": 70.21,
#             "timezone": 5.0,
#             "place": "Ahmedabad, Gujarat, India",
#             "gender": "Female",
#             "name": "User",
#             "seconds": 26,
#             "sunrise": "6:2:52",
#             "sunset": "18:41:51",
#             "ayanamsha": 23.83804
#         },
#         "karak": [
#             {
#                 "planet_name": "SUN",
#                 "char_karak": "Dara Karak",
#                 "sthir_karak": "Gnati Karak"
#             },
#             {
#                 "planet_name": "MOON",
#                 "char_karak": "Putra Karak",
#                 "sthir_karak": "Bhratru Karak"
#             },
#             {
#                 "planet_name": "MERCURY",
#                 "char_karak": "Matru Karak",
#                 "sthir_karak": "Dara Karak"
#             },
#             {
#                 "planet_name": "VENUS",
#                 "char_karak": "Bhratru Karak",
#                 "sthir_karak": "Amatya Karak"
#             },
#             {
#                 "planet_name": "MARS",
#                 "char_karak": "Amatya Karak",
#                 "sthir_karak": "Matru Karak"
#             },
#             {
#                 "planet_name": "JUPITER",
#                 "char_karak": "Atma Karak",
#                 "sthir_karak": "Atma Karak"
#             },
#             {
#                 "planet_name": "SATURN",
#                 "char_karak": None,
#                 "sthir_karak": None
#             },
#             {
#                 "planet_name": "RAHU",
#                 "char_karak": None,
#                 "sthir_karak": None
#             },
#             {
#                 "planet_name": "KETU",
#                 "char_karak": None,
#                 "sthir_karak": None
#             },
#             {
#                 "planet_name": "URANUS",
#                 "char_karak": "Gnati Karak",
#                 "sthir_karak": "Putra Karak"
#             }
#         ],
#         "major_dasha_dtls": [
#             {
#                 "planet_num": 2,
#                 "planet": "MERCURY",
#                 "start": "Birth",
#                 "end": "28-11-2005",
#                 "is_birth_dasha": True
#             },
#             {
#                 "planet_num": 8,
#                 "planet": "KETU",
#                 "start": "28-11-2005",
#                 "end": "27-11-2012",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 3,
#                 "planet": "VENUS",
#                 "start": "27-11-2012",
#                 "end": "27-11-2032",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 0,
#                 "planet": "SUN",
#                 "start": "27-11-2032",
#                 "end": "28-11-2038",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 1,
#                 "planet": "MOON",
#                 "start": "28-11-2038",
#                 "end": "27-11-2048",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 4,
#                 "planet": "MARS",
#                 "start": "27-11-2048",
#                 "end": "28-11-2055",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 7,
#                 "planet": "RAHU",
#                 "start": "28-11-2055",
#                 "end": "28-11-2073",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 5,
#                 "planet": "JUPITER",
#                 "start": "28-11-2073",
#                 "end": "28-11-2089",
#                 "is_birth_dasha": False
#             },
#             {
#                 "planet_num": 6,
#                 "planet": "SATURN",
#                 "start": "28-11-2089",
#                 "end": "28-11-2108",
#                 "is_birth_dasha": False
#             }
#         ],
#         "planet_ext_dtls": [
#             {
#                 "id": 12,
#                 "name": "Ascendant",
#                 "fullDegree": 10.44,
#                 "normDegree": 10.442644507108184,
#                 "speed": 0,
#                 "isRetro": False,
#                 "sign": "Libra",
#                 "signLord": "Venus",
#                 "nakshatra": "Swati",
#                 "nakshatra_pad": 2,
#                 "nakshatraLord": "Rahu",
#                 "house": 1,
#                 "is_planet_set": False,
#                 "planet_awastha": "--"
#             },
#             {
#                 "id": 0,
#                 "name": "SUN",
#                 "house": 11,
#                 "fullDegree": 4.15,
#                 "normDegree": 4.14833394983458,
#                 "speed": 0.96,
#                 "isRetro": "False",
#                 "sign": "Leo",
#                 "signLord": "Sun",
#                 "nakshatra": "Magha",
#                 "nakshatraLord": "Ketu",
#                 "nakshatra_pad": 2,
#                 "status": "MOOLTRIKONA",
#                 "is_planet_set": False,
#                 "planet_awastha": "Bala",
#                 "relation": "Owned"
#             },
#             {
#                 "id": 1,
#                 "name": "MOON",
#                 "house": 10,
#                 "fullDegree": 24.3,
#                 "normDegree": 24.297575427201608,
#                 "speed": 12.72,
#                 "isRetro": "False",
#                 "sign": "Cancer",
#                 "signLord": "Moon",
#                 "nakshatra": "Ashlesha",
#                 "nakshatraLord": "Mercury",
#                 "nakshatra_pad": 3,
#                 "status": "MOOLTRIKONA",
#                 "is_planet_set": True,
#                 "planet_awastha": "Bala",
#                 "relation": "Owned"
#             },
#             {
#                 "id": 2,
#                 "name": "MERCURY",
#                 "house": 10,
#                 "fullDegree": 22.58,
#                 "normDegree": 22.578706773566267,
#                 "speed": -0.33,
#                 "isRetro": "True",
#                 "sign": "Cancer",
#                 "signLord": "Moon",
#                 "nakshatra": "Ashlesha",
#                 "nakshatraLord": "Mercury",
#                 "nakshatra_pad": 2,
#                 "status": "ENEMY",
#                 "is_planet_set": True,
#                 "planet_awastha": "Kumara",
#                 "relation": ""
#             },
#             {
#                 "id": 3,
#                 "name": "VENUS",
#                 "house": 10,
#                 "fullDegree": 15.77,
#                 "normDegree": 15.770617916320191,
#                 "speed": 1.23,
#                 "isRetro": "False",
#                 "sign": "Cancer",
#                 "signLord": "Moon",
#                 "nakshatra": "Pushya",
#                 "nakshatraLord": "Saturn",
#                 "nakshatra_pad": 4,
#                 "status": "ENEMY",
#                 "is_planet_set": False,
#                 "planet_awastha": "Yuva",
#                 "relation": ""
#             },
#             {
#                 "id": 4,
#                 "name": "MARS",
#                 "house": 10,
#                 "fullDegree": 6.45,
#                 "normDegree": 6.446587281644383,
#                 "speed": 0.64,
#                 "isRetro": "False",
#                 "sign": "Cancer",
#                 "signLord": "Moon",
#                 "nakshatra": "Pushya",
#                 "nakshatraLord": "Saturn",
#                 "nakshatra_pad": 1,
#                 "status": "DEBILITATED",
#                 "is_planet_set": False,
#                 "planet_awastha": "Vriddha",
#                 "relation": "Debilitated"
#             },
#             {
#                 "id": 5,
#                 "name": "JUPITER",
#                 "house": 6,
#                 "fullDegree": 2.39,
#                 "normDegree": 2.389896306131334,
#                 "speed": -0.1,
#                 "isRetro": "True",
#                 "sign": "Pisces",
#                 "signLord": "Jupiter",
#                 "nakshatra": "Purva Bhadrapada",
#                 "nakshatraLord": "Jupiter",
#                 "nakshatra_pad": 4,
#                 "status": "OWNED",
#                 "is_planet_set": False,
#                 "planet_awastha": "Mrita",
#                 "relation": "Owned"
#             },
#             {
#                 "id": 6,
#                 "name": "SATURN",
#                 "house": 7,
#                 "fullDegree": 9.77,
#                 "normDegree": 9.766225243492656,
#                 "speed": -0.01,
#                 "isRetro": "True",
#                 "sign": "Aries",
#                 "signLord": "Mars",
#                 "nakshatra": "Ashwini",
#                 "nakshatraLord": "Ketu",
#                 "nakshatra_pad": 3,
#                 "status": "ENEMY",
#                 "is_planet_set": False,
#                 "planet_awastha": "Kumara",
#                 "relation": "Debilitated"
#             },
#             {
#                 "id": 7,
#                 "name": "RAHU",
#                 "house": 11,
#                 "fullDegree": 7.59,
#                 "normDegree": 7.591172125063693,
#                 "speed": -0.05,
#                 "isRetro": "True",
#                 "sign": "Leo",
#                 "signLord": "Sun",
#                 "nakshatra": "Magha",
#                 "nakshatraLord": "Ketu",
#                 "nakshatra_pad": 3,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Kumara",
#                 "relation": ""
#             },
#             {
#                 "id": 8,
#                 "name": "KETU",
#                 "house": 5,
#                 "fullDegree": 7.59,
#                 "normDegree": 7.591172125063679,
#                 "speed": -0.05,
#                 "isRetro": "True",
#                 "sign": "Aquarius",
#                 "signLord": "Saturn",
#                 "nakshatra": "Shatabhisha",
#                 "nakshatraLord": "Rahu",
#                 "nakshatra_pad": 1,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Kumara",
#                 "relation": ""
#             },
#             {
#                 "id": 9,
#                 "name": "NEPTUNE",
#                 "house": 4,
#                 "fullDegree": 6.2,
#                 "normDegree": 6.204407660698735,
#                 "speed": 359.98,
#                 "isRetro": "False",
#                 "sign": "Capricorn",
#                 "signLord": "Saturn",
#                 "nakshatra": "Uttara Ashadha",
#                 "nakshatraLord": "Sun",
#                 "nakshatra_pad": 3,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Vriddha",
#                 "relation": ""
#             },
#             {
#                 "id": 10,
#                 "name": "URANUS",
#                 "house": 4,
#                 "fullDegree": 16.23,
#                 "normDegree": 16.2296501323616,
#                 "speed": 359.96,
#                 "isRetro": "False",
#                 "sign": "Capricorn",
#                 "signLord": "Saturn",
#                 "nakshatra": "Shravana",
#                 "nakshatraLord": "Moon",
#                 "nakshatra_pad": 2,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Yuva",
#                 "relation": ""
#             },
#             {
#                 "id": 11,
#                 "name": "PLUTO",
#                 "house": 2,
#                 "fullDegree": 11.47,
#                 "normDegree": 11.46697234664677,
#                 "speed": 0.0,
#                 "isRetro": "False",
#                 "sign": "Scorpio",
#                 "signLord": "Mars",
#                 "nakshatra": "Anuradha",
#                 "nakshatraLord": "Saturn",
#                 "nakshatra_pad": 3,
#                 "status": None,
#                 "is_planet_set": False,
#                 "planet_awastha": "Vriddha",
#                 "relation": ""
#             }
#         ],
#         "all_mahadasha": [
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "ME-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "Birth",
#                         "end": "12-Dec-2000"
#                     },
#                     {
#                         "planet_sequence": "ME-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "12-Dec-2000",
#                         "end": "20-Mar-2003"
#                     },
#                     {
#                         "planet_sequence": "ME-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "20-Mar-2003",
#                         "end": "27-Nov-2005"
#                     }
#                 ],
#                 "planet": "MERCURY",
#                 "start": "Birth",
#                 "end": "27-Nov-2005"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "KE-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "27-Nov-2005",
#                         "end": "25-Apr-2006"
#                     },
#                     {
#                         "planet_sequence": "KE-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "25-Apr-2006",
#                         "end": "25-Jun-2007"
#                     },
#                     {
#                         "planet_sequence": "KE-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "25-Jun-2007",
#                         "end": "31-Oct-2007"
#                     },
#                     {
#                         "planet_sequence": "KE-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "31-Oct-2007",
#                         "end": "31-May-2008"
#                     },
#                     {
#                         "planet_sequence": "KE-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "31-May-2008",
#                         "end": "27-Oct-2008"
#                     },
#                     {
#                         "planet_sequence": "KE-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "27-Oct-2008",
#                         "end": "15-Nov-2009"
#                     },
#                     {
#                         "planet_sequence": "KE-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "15-Nov-2009",
#                         "end": "22-Oct-2010"
#                     },
#                     {
#                         "planet_sequence": "KE-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "22-Oct-2010",
#                         "end": "01-Dec-2011"
#                     },
#                     {
#                         "planet_sequence": "KE-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "01-Dec-2011",
#                         "end": "27-Nov-2012"
#                     }
#                 ],
#                 "planet": "KETU",
#                 "start": "27-Nov-2005",
#                 "end": "27-Nov-2012"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "VE-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "27-Nov-2012",
#                         "end": "28-Mar-2016"
#                     },
#                     {
#                         "planet_sequence": "VE-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "28-Mar-2016",
#                         "end": "29-Mar-2017"
#                     },
#                     {
#                         "planet_sequence": "VE-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "29-Mar-2017",
#                         "end": "27-Nov-2018"
#                     },
#                     {
#                         "planet_sequence": "VE-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "27-Nov-2018",
#                         "end": "27-Jan-2020"
#                     },
#                     {
#                         "planet_sequence": "VE-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "27-Jan-2020",
#                         "end": "27-Jan-2023"
#                     },
#                     {
#                         "planet_sequence": "VE-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "27-Jan-2023",
#                         "end": "27-Sep-2025"
#                     },
#                     {
#                         "planet_sequence": "VE-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "27-Sep-2025",
#                         "end": "27-Nov-2028"
#                     },
#                     {
#                         "planet_sequence": "VE-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "27-Nov-2028",
#                         "end": "28-Sep-2031"
#                     },
#                     {
#                         "planet_sequence": "VE-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "28-Sep-2031",
#                         "end": "27-Nov-2032"
#                     }
#                 ],
#                 "planet": "VENUS",
#                 "start": "27-Nov-2012",
#                 "end": "27-Nov-2032"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "SU-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "27-Nov-2032",
#                         "end": "16-Mar-2033"
#                     },
#                     {
#                         "planet_sequence": "SU-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "16-Mar-2033",
#                         "end": "15-Sep-2033"
#                     },
#                     {
#                         "planet_sequence": "SU-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "15-Sep-2033",
#                         "end": "21-Jan-2034"
#                     },
#                     {
#                         "planet_sequence": "SU-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "21-Jan-2034",
#                         "end": "16-Dec-2034"
#                     },
#                     {
#                         "planet_sequence": "SU-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "16-Dec-2034",
#                         "end": "04-Oct-2035"
#                     },
#                     {
#                         "planet_sequence": "SU-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "04-Oct-2035",
#                         "end": "15-Sep-2036"
#                     },
#                     {
#                         "planet_sequence": "SU-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "15-Sep-2036",
#                         "end": "22-Jul-2037"
#                     },
#                     {
#                         "planet_sequence": "SU-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "22-Jul-2037",
#                         "end": "27-Nov-2037"
#                     },
#                     {
#                         "planet_sequence": "SU-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "27-Nov-2037",
#                         "end": "27-Nov-2038"
#                     }
#                 ],
#                 "planet": "SUN",
#                 "start": "27-Nov-2032",
#                 "end": "27-Nov-2038"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "MO-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "27-Nov-2038",
#                         "end": "28-Sep-2039"
#                     },
#                     {
#                         "planet_sequence": "MO-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "28-Sep-2039",
#                         "end": "28-Apr-2040"
#                     },
#                     {
#                         "planet_sequence": "MO-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "28-Apr-2040",
#                         "end": "28-Oct-2041"
#                     },
#                     {
#                         "planet_sequence": "MO-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "28-Oct-2041",
#                         "end": "27-Feb-2043"
#                     },
#                     {
#                         "planet_sequence": "MO-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "27-Feb-2043",
#                         "end": "27-Sep-2044"
#                     },
#                     {
#                         "planet_sequence": "MO-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "27-Sep-2044",
#                         "end": "26-Feb-2046"
#                     },
#                     {
#                         "planet_sequence": "MO-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "26-Feb-2046",
#                         "end": "27-Sep-2046"
#                     },
#                     {
#                         "planet_sequence": "MO-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "27-Sep-2046",
#                         "end": "28-May-2048"
#                     },
#                     {
#                         "planet_sequence": "MO-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "28-May-2048",
#                         "end": "27-Nov-2048"
#                     }
#                 ],
#                 "planet": "MOON",
#                 "start": "27-Nov-2038",
#                 "end": "27-Nov-2048"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "MA-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "27-Nov-2048",
#                         "end": "25-Apr-2049"
#                     },
#                     {
#                         "planet_sequence": "MA-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "25-Apr-2049",
#                         "end": "13-May-2050"
#                     },
#                     {
#                         "planet_sequence": "MA-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "13-May-2050",
#                         "end": "19-Apr-2051"
#                     },
#                     {
#                         "planet_sequence": "MA-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "19-Apr-2051",
#                         "end": "28-May-2052"
#                     },
#                     {
#                         "planet_sequence": "MA-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "28-May-2052",
#                         "end": "25-May-2053"
#                     },
#                     {
#                         "planet_sequence": "MA-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "25-May-2053",
#                         "end": "22-Oct-2053"
#                     },
#                     {
#                         "planet_sequence": "MA-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "22-Oct-2053",
#                         "end": "22-Dec-2054"
#                     },
#                     {
#                         "planet_sequence": "MA-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "22-Dec-2054",
#                         "end": "29-Apr-2055"
#                     },
#                     {
#                         "planet_sequence": "MA-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "29-Apr-2055",
#                         "end": "28-Nov-2055"
#                     }
#                 ],
#                 "planet": "MARS",
#                 "start": "27-Nov-2048",
#                 "end": "28-Nov-2055"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "RA-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "28-Nov-2055",
#                         "end": "10-Aug-2058"
#                     },
#                     {
#                         "planet_sequence": "RA-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "10-Aug-2058",
#                         "end": "02-Jan-2061"
#                     },
#                     {
#                         "planet_sequence": "RA-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "02-Jan-2061",
#                         "end": "09-Nov-2063"
#                     },
#                     {
#                         "planet_sequence": "RA-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "09-Nov-2063",
#                         "end": "29-May-2066"
#                     },
#                     {
#                         "planet_sequence": "RA-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "29-May-2066",
#                         "end": "16-Jun-2067"
#                     },
#                     {
#                         "planet_sequence": "RA-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "16-Jun-2067",
#                         "end": "16-Jun-2070"
#                     },
#                     {
#                         "planet_sequence": "RA-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "16-Jun-2070",
#                         "end": "11-May-2071"
#                     },
#                     {
#                         "planet_sequence": "RA-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "11-May-2071",
#                         "end": "09-Nov-2072"
#                     },
#                     {
#                         "planet_sequence": "RA-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "09-Nov-2072",
#                         "end": "27-Nov-2073"
#                     }
#                 ],
#                 "planet": "RAHU",
#                 "start": "28-Nov-2055",
#                 "end": "27-Nov-2073"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "JU-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "27-Nov-2073",
#                         "end": "15-Jan-2076"
#                     },
#                     {
#                         "planet_sequence": "JU-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "15-Jan-2076",
#                         "end": "29-Jul-2078"
#                     },
#                     {
#                         "planet_sequence": "JU-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "29-Jul-2078",
#                         "end": "02-Nov-2080"
#                     },
#                     {
#                         "planet_sequence": "JU-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "02-Nov-2080",
#                         "end": "09-Oct-2081"
#                     },
#                     {
#                         "planet_sequence": "JU-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "09-Oct-2081",
#                         "end": "09-Jun-2084"
#                     },
#                     {
#                         "planet_sequence": "JU-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "09-Jun-2084",
#                         "end": "29-Mar-2085"
#                     },
#                     {
#                         "planet_sequence": "JU-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "29-Mar-2085",
#                         "end": "29-Jul-2086"
#                     },
#                     {
#                         "planet_sequence": "JU-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "29-Jul-2086",
#                         "end": "04-Jul-2087"
#                     },
#                     {
#                         "planet_sequence": "JU-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "04-Jul-2087",
#                         "end": "27-Nov-2089"
#                     }
#                 ],
#                 "planet": "JUPITER",
#                 "start": "27-Nov-2073",
#                 "end": "27-Nov-2089"
#             },
#             {
#                 "dashas": [
#                     {
#                         "planet_sequence": "SA-SA",
#                         "planet_small": "Sa",
#                         "planet_num": 6,
#                         "planet": "SATURN",
#                         "start": "27-Nov-2089",
#                         "end": "30-Nov-2092"
#                     },
#                     {
#                         "planet_sequence": "SA-ME",
#                         "planet_small": "Me",
#                         "planet_num": 2,
#                         "planet": "MERCURY",
#                         "start": "30-Nov-2092",
#                         "end": "10-Aug-2095"
#                     },
#                     {
#                         "planet_sequence": "SA-KE",
#                         "planet_small": "Ke",
#                         "planet_num": 8,
#                         "planet": "KETU",
#                         "start": "10-Aug-2095",
#                         "end": "18-Sep-2096"
#                     },
#                     {
#                         "planet_sequence": "SA-VE",
#                         "planet_small": "Ve",
#                         "planet_num": 3,
#                         "planet": "VENUS",
#                         "start": "18-Sep-2096",
#                         "end": "18-Nov-2099"
#                     },
#                     {
#                         "planet_sequence": "SA-SU",
#                         "planet_small": "Su",
#                         "planet_num": 0,
#                         "planet": "SUN",
#                         "start": "18-Nov-2099",
#                         "end": "31-Oct-2100"
#                     },
#                     {
#                         "planet_sequence": "SA-MO",
#                         "planet_small": "Mo",
#                         "planet_num": 1,
#                         "planet": "MOON",
#                         "start": "31-Oct-2100",
#                         "end": "02-Jun-2102"
#                     },
#                     {
#                         "planet_sequence": "SA-MA",
#                         "planet_small": "Ma",
#                         "planet_num": 4,
#                         "planet": "MARS",
#                         "start": "02-Jun-2102",
#                         "end": "12-Jul-2103"
#                     },
#                     {
#                         "planet_sequence": "SA-RA",
#                         "planet_small": "Ra",
#                         "planet_num": 7,
#                         "planet": "RAHU",
#                         "start": "12-Jul-2103",
#                         "end": "18-May-2106"
#                     },
#                     {
#                         "planet_sequence": "SA-JU",
#                         "planet_small": "Ju",
#                         "planet_num": 5,
#                         "planet": "JUPITER",
#                         "start": "18-May-2106",
#                         "end": "28-Nov-2108"
#                     }
#                 ],
#                 "planet": "SATURN",
#                 "start": "27-Nov-2089",
#                 "end": "28-Nov-2108"
#             }
#         ],
#         "gemstone_recommendation": {
#             "astromall_gemstone_list": [
#                 {
#                     "sub_category_id": 4,
#                     "name": "Emerald",
#                     "sub_category_name": "Emerald (Career Growth)",
#                     "image": "https://aws.astrotalk.com/images/57595cfb-8259-40cd-9b11-ed52d3705f8c.jpeg",
#                     "product_type_id": 98
#                 },
#                 {
#                     "sub_category_id": 333,
#                     "name": "Blue Sapphire",
#                     "sub_category_name": "Neelam (financial growth)",
#                     "image": "https://aws.astrotalk.com/images/a926f084-e16c-4cac-a27e-1a6512486890.jpeg",
#                     "product_type_id": 98
#                 },
#                 {
#                     "sub_category_id": 341,
#                     "name": "Zircon",
#                     "sub_category_name": "Natural Zircon",
#                     "image": "https://aws.astrotalk.com/images/18dbb170-91e5-4861-883d-907c14bcf11a.jpg",
#                     "product_type_id": 3
#                 },
#                 {
#                     "sub_category_id": 8,
#                     "name": "Pearl",
#                     "sub_category_name": "Pearl (Calmness)",
#                     "image": "https://aws.astrotalk.com/images/2e788b29-70f0-41c4-9c07-dccde2dac06c.jpg",
#                     "product_type_id": 3
#                 }
#             ]
#         }
#     }


# Order of varna from lowest to highest spiritual level
VARNA_ORDER = {"Shudra": 1, "Vaishya": 2, "Kshatriya": 3, "Brahmin": 4}


# Vashya koota (girl rows, boy columns). Values are out of 2 points.
VASHYA_POINTS = {
    "Chatushpad": {"Chatushpad": 2, "Manav": 1, "Jalchar": 1, "Vanchar": 2, "Keet": 0},
    "Manav": {"Chatushpad": 1, "Manav": 2, "Jalchar": 0, "Vanchar": 1, "Keet": 1},
    "Jalchar": {"Chatushpad": 1, "Manav": 0, "Jalchar": 2, "Vanchar": 0, "Keet": 1},
    "Vanchar": {"Chatushpad": 2, "Manav": 1, "Jalchar": 0, "Vanchar": 2, "Keet": 0},
    "Keet": {"Chatushpad": 0, "Manav": 1, "Jalchar": 1, "Vanchar": 0, "Keet": 2},
}


# 27 nakshatras in order
NAKSHATRAS = [
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashirsha", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
    "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha",
    "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha",
    "Shravana", "Dhanishta", "Shatabhisha", "Purva Bhadrapada",
    "Uttara Bhadrapada", "Revati",
]

TARA_SEQUENCE = [
    "Janma", "Sampat", "Vipat", "Kshema", "Pratyari",
    "Sadhaka", "Naidhana", "Mitra", "Ati-mitra",
]

# Standard Tara koota points (max 3)
TARA_POINTS = {
    "Janma": 0.0,
    "Sampat": 1.5,
    "Vipat": 0.0,
    "Kshema": 1.5,
    "Pratyari": 0.0,
    "Sadhaka": 1.5,
    "Naidhana": 0.0,  # also called Vadh
    "Mitra": 1.5,
    "Ati-mitra": 3.0,
}


# Simplified Yoni groups so that different naming styles map to a base label
YONI_BASE = {
    "Ashwa": "Horse", "Gaja": "Elephant", "Mesha": "Sheep", "Chaga": "Sheep",
    "Sarpa": "Serpent", "Shwan": "Dog", "Shvaan": "Dog",
    "Marjar": "Cat", "Marjaar": "Cat", "Marjara": "Cat",
    "Mushaka": "Rat", "Gau": "Cow", "Mahisha": "Buffalo",
    "Vyaghra": "Tiger", "Mriga": "Deer", "Vanara": "Monkey",
    "Nakula": "Mongoose", "Simha": "Lion",
}


# Permanent planetary friendships (Graha Maitri)
PLANET_FRIENDS = {
    "Sun": {"Moon", "Mars", "Jupiter"},
    "Moon": {"Sun", "Mercury"},
    "Mars": {"Sun", "Moon", "Jupiter"},
    "Mercury": {"Sun", "Venus"},
    "Jupiter": {"Sun", "Moon", "Mars"},
    "Venus": {"Mercury", "Saturn"},
    "Saturn": {"Mercury", "Venus"},
}

PLANET_ENEMIES = {
    "Sun": {"Venus", "Saturn"},
    "Moon": set(),
    "Mars": {"Mercury"},
    "Mercury": {"Moon"},
    "Jupiter": {"Mercury", "Venus"},
    "Venus": {"Sun", "Moon"},
    "Saturn": {"Sun", "Moon", "Mars"},
}


# Gana koota matrix (girl rows, boy columns), out of 6 points
GANA_POINTS = {
    "Dev": {"Dev": 6, "Manushya": 5, "Rakshasa": 0},
    "Manushya": {"Dev": 5, "Manushya": 6, "Rakshasa": 1},
    "Rakshasa": {"Dev": 0, "Manushya": 1, "Rakshasa": 6},
}


# Zodiac sign order for Bhakoot (Moon sign relationship)
SIGN_INDEX = {
    "Aries": 1, "Taurus": 2, "Gemini": 3, "Cancer": 4,
    "Leo": 5, "Virgo": 6, "Libra": 7, "Scorpio": 8,
    "Sagittarius": 9, "Capricorn": 10, "Aquarius": 11, "Pisces": 12,
}


def _get_astro(kundli):
    """Return the astro_dtls dict from a kundli structure."""
    return kundli.get("astro_dtls", {}) or {}


def _planet_relation(p1, p2):
    p1 = (p1 or "").strip().title()
    p2 = (p2 or "").strip().title()
    if not p1 or not p2:
        return "neutral"
    if p2 in PLANET_FRIENDS.get(p1, set()):
        return "friend"
    if p2 in PLANET_ENEMIES.get(p1, set()):
        return "enemy"
    return "neutral"


def _normalize_yoni(name):
    base = YONI_BASE.get((name or "").strip(), None)
    return base or (name or "").strip()


def calculate_varna_koota(boy_astro, girl_astro):
    max_points = 1.0
    b = boy_astro.get("Varna")
    g = girl_astro.get("Varna")
    if b not in VARNA_ORDER or g not in VARNA_ORDER:
        return 0.0, max_points
    return (1.0 if VARNA_ORDER[b] >= VARNA_ORDER[g] else 0.0), max_points


def calculate_vashya_koota(boy_astro, girl_astro):
    max_points = 2.0
    b = boy_astro.get("Vashya")
    g = girl_astro.get("Vashya")
    try:
        return float(VASHYA_POINTS[g][b]), max_points
    except Exception:
        return 0.0, max_points


def calculate_tara_koota(boy_astro, girl_astro):
    max_points = 3.0
    b_nak = boy_astro.get("Naksahtra")
    g_nak = girl_astro.get("Naksahtra")
    try:
        g_idx = NAKSHATRAS.index(g_nak)
        b_idx = NAKSHATRAS.index(b_nak)
    except ValueError:
        return 0.0, max_points
    diff = (b_idx - g_idx) % 27
    step = diff or 27
    tara_name = TARA_SEQUENCE[(step - 1) % 9]
    points = TARA_POINTS.get(tara_name, 0.0)
    return points, max_points


def calculate_yoni_koota(boy_astro, girl_astro):
    """Simplified Yoni koota: same yoni = 4, different = 2.

    Full traditional Yoni compatibility uses a 14x14 matrix. To keep the
    implementation compact we use a simple but reasonable rule here.
    """
    max_points = 4.0
    b = _normalize_yoni(boy_astro.get("Yoni"))
    g = _normalize_yoni(girl_astro.get("Yoni"))
    if not b or not g:
        return 0.0, max_points
    if b == g:
        return 4.0, max_points
    return 2.0, max_points


def calculate_graha_maitri_koota(boy_astro, girl_astro):
    max_points = 5.0
    b = (boy_astro.get("SignLord") or "").strip().title()
    g = (girl_astro.get("SignLord") or "").strip().title()
    if not b or not g:
        return 0.0, max_points
    if b == g:
        return 5.0, max_points
    rel1 = _planet_relation(b, g)
    rel2 = _planet_relation(g, b)
    score = 0.0
    for rel in (rel1, rel2):
        if rel == "friend":
            score += 2.5
        elif rel == "neutral":
            score += 1.5
    return min(score, max_points), max_points


def calculate_gana_koota(boy_astro, girl_astro):
    max_points = 6.0
    b = boy_astro.get("Gan")
    g = girl_astro.get("Gan")
    try:
        return float(GANA_POINTS[g][b]), max_points
    except Exception:
        return 0.0, max_points


def calculate_bhakoot_koota(boy_astro, girl_astro):
    max_points = 7.0
    b_sign = boy_astro.get("sign")
    g_sign = girl_astro.get("sign")
    if b_sign not in SIGN_INDEX or g_sign not in SIGN_INDEX:
        return 0.0, max_points
    b = SIGN_INDEX[b_sign]
    g = SIGN_INDEX[g_sign]
    diff = abs(b - g)
    if diff in (1, 4, 5, 7, 8, 11):  # 2/12, 5/9, 6/8 relationships
        return 0.0, max_points
    return 7.0, max_points


def calculate_nadi_koota(boy_astro, girl_astro):
    max_points = 8.0
    b = (boy_astro.get("Nadi") or "").strip()
    g = (girl_astro.get("Nadi") or "").strip()
    if not b or not g:
        return 0.0, max_points
    if b == g:
        return 0.0, max_points
    return 8.0, max_points


def _interpret_match(total):
    if total < 18:
        return "Low compatibility (below generally accepted threshold)."
    if total < 24:
        return "Average compatibility."
    if total < 28:
        return "Good compatibility."
    return "Very good compatibility."


def calculate_kundli_match(boy_kundli, girl_kundli):
    """Calculate Ashta Koota score between two kundlis.

    Returns a dict with individual koota scores and total (out of 36).
    """
    boy_astro = _get_astro(boy_kundli)
    girl_astro = _get_astro(girl_kundli)

    results = {}
    total = 0.0

    for name, func in [
        ("varna", calculate_varna_koota),
        ("vashya", calculate_vashya_koota),
        ("tara", calculate_tara_koota),
        ("yoni", calculate_yoni_koota),
        ("graha_maitri", calculate_graha_maitri_koota),
        ("gana", calculate_gana_koota),
        ("bhakoot", calculate_bhakoot_koota),
        ("nadi", calculate_nadi_koota),
    ]:
        score, max_points = func(boy_astro, girl_astro)
        results[name] = {"score": score, "max": max_points}
        total += score

    results["total"] = total
    results["max_total"] = 36.0
    results["interpretation"] = _interpret_match(total)
    return results

def getting_kundli_based_on_user_birth_data(user_data):
    try:
        url = "https://api.kundali.astrotalk.com/v1/combined/general"

        payload = json.dumps({
          "detail": user_data,
          "languageId": 1
        })
        headers = {
          'Content-Type': 'application/json'
        }

        response = requests.request("POST", url, headers=headers, data=payload)

        kundli = json.loads(response.text)

        return kundli.get("data")

    except Exception as e:
        print(e)
        return {}


if __name__ == "__main__":
    boy_birth_data = {
        "name": "harshit gadhiya",
        "gender": "Male",
        "hour": 8,
        "min": 20,
        "sec": 12,
        "day": 17,
        "month": 11,
        "year": 2000,
        "tzone": 5.5,
        "lon": 72.58727,
        "lat": 23.02579,
        "place": "Ahmedabad, Gujarat, India",
    }

    girl_birth_data = {
        "name": "ruchita chovatiya",
        "gender": "Female",
        "hour": 10,
        "min": 47,
        "sec": 26,
        "day": 21,
        "month": 8,
        "year": 1998,
        "tzone": 5.0,
        "lon": 70.21061,
        "lat": 18.03333,
        "place": "Ahmedabad, Gujarat, India",
    }

    boy_kundli_data = getting_kundli_based_on_user_birth_data(boy_birth_data)
    girl_kundli_data = getting_kundli_based_on_user_birth_data(girl_birth_data)
    match_result = calculate_kundli_match(boy_kundli_data, girl_kundli_data)
    print(json.dumps(match_result, indent=2))
