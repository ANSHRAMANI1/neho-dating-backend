import random
from pymongo import MongoClient
import sys
import os
import time

# Add the project root to the path so we can import kundli_matching
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from kundli_matching import getting_kundli_based_on_user_birth_data

client = MongoClient("mongodb+srv://info_db_user:m7AZeg5WfuZDP52J@nehodating.vhn8cqi.mongodb.net/")

db = client["neho_dating"]

coll = db["users"]

all_data = list(coll.find({}))
all_dates = []
all_pob = []
all_birth_time = []
all_bio = []
for var in all_data:
    all_dates.append(var["dob"])
    all_pob.append({"pob": var["place_of_birth"], "pob_latitude": var["place_birth_latitude"], "pob_longitude": var["place_birth_longitude"]})
    all_birth_time.append(var["birth_time"])
    all_bio.append(var["bio"])

all_dates = list(set(all_dates))
all_birth_time = list(set(all_birth_time))
all_bio = list(set(all_bio))

boys_usernames = [
    "aarav_x", "rohan_raj", "dev_k", "arjun007", "krish_s", "virajx",
    "ishan_v", "jay_patel", "aditya_r", "mihir_99", "yash_mehta",
    "rudra_k", "dhruv_x", "harsh_g", "om_p", "karan_j", "nikhil_r",
    "tanay_s", "sahil_18", "parth_d", "vishal_01", "ankit_m",
    "rohit_k", "deepak_s", "akshay_r", "mayank_x", "kunal_p",
    "manav_s", "neel_7", "aryan_11", "vivaan_x", "tejas_r",
    "siddh_x", "rajveer_9", "shivam_k", "anmol_s", "varun_r",
    "ayush_08", "laksh_x", "rishit_s", "hardik_18", "sameer_k",
    "pranav_r", "abhay_x", "navin_s", "suresh_k", "rahul_01",
    "vinay_r", "alok_x", "piyush_s", "ajay_k", "sunil_r",
    "gautam_x", "nitesh_s", "akash_k", "sanjay_r", "umang_x",
    "chirag_s", "bhavesh_k", "jitendra_r", "kalpesh_x",
    "darshan_s", "paresh_k", "rajesh_r", "mukesh_x",
    "mahesh_s", "kirtan_k", "ketan_r", "tushar_x",
    "yogesh_s", "dinesh_k", "hitesh_r", "sachin_x",
    "pratik_s", "vimal_k", "naresh_r", "rakesh_x",
    "kamlesh_s", "narayan_k", "shailesh_r", "jayesh_x",
    "ashok_s", "dilip_k", "bhavin_r", "nayan_x",
    "anand_s", "pragnesh_k", "viral_r", "mitul_x"
]

girls_usernames = [
    "aanya_x", "riya_01", "kavya_s", "isha_r", "diya_99", "ananya_p",
    "khushi_x", "nisha_k", "pihu_s", "meera_r", "shruti_11",
    "tanvi_x", "neha_s", "pooja_r", "simran_k", "avani_x",
    "komal_s", "bhavya_r", "palak_18", "sneha_k", "payal_x",
    "sonal_s", "mansi_r", "rupal_k", "charmi_x", "kajal_s",
    "priya_r", "swati_k", "juhi_x", "nidhi_s", "rekha_r",
    "arpita_k", "heena_x", "rashmi_s", "deepa_r", "jyoti_k",
    "alka_x", "poonam_s", "seema_r", "usha_k", "kiran_x",
    "bharti_s", "lata_r", "meenakshi_k", "sarita_x",
    "manisha_s", "asha_r", "vibha_k", "neelam_x",
    "rekha_s", "sunita_r", "kamini_k", "geeta_x",
    "yogita_s", "sarla_r", "vandana_k", "savita_x",
    "kalpana_s", "madhuri_r", "renuka_k", "shobha_x",
    "archana_s", "shilpa_r", "namrata_k", "kavita_x",
    "ritu_s", "kirti_r", "rashika_k", "shweta_x",
    "poornima_s", "varsha_r", "pankhuri_k", "suman_x",
    "divya_s", "anjali_r", "pragati_k", "monika_x",
    "tanya_s", "radhika_r", "bhavana_k", "sakshi_x",
    "vaishali_s", "soniya_r", "neel_x", "harsha_s",
    "janvi_r", "nikita_k", "aarohi_x", "suhani_s"
]

male_images = [
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061125_ac11560f.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061201_183aa2c3.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061234_bfbfed7e.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061314_8f5916be.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061358_97c7fc84.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061429_5e82de14.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061507_81cfea30.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061544_fb4a8e19.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061625_30d2e77d.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061703_fdfd3727.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061743_cad64156.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061853_2c47c147.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_061942_7ce599f0.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062025_002ce01f.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062118_a3474cc7.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062224_0326935d.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062332_ae34fcbc.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062426_de793bd9.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062517_9467713b.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062603_36983fdd.jpg"
]

female_images = [
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062701_b7d78eb9.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062739_6a225b84.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062804_c301b42d.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062829_08e0ad2d.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_062954_9e2f8ad6.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063028_66a5f7f2.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063058_fc1dce97.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063156_a8c563c3.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063235_5feb43f1.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063318_ff571283.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063345_fafd1ffc.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063421_40d3d92f.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063517_00a07ba4.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063612_c5e2c0e5.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063811_a941d8d6.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_063931_f8079531.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_064017_038cf512.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_064055_00cf070a.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_064218_f8cd43d0.jpg",
    "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69257fa34fa77ee483c94ae0/20251128_064313_30a60f61.jpg"
]

interests = [
    "harry_potter",
"90s_kid",
"soundcloud",
"spa",
"self_care",
"dogs",
"wine",
"gin_tonic",
"baking",
"camping",
"museums_galleries",
"house_parties",
"watching_movies",
"foodie",
"vegetarian",
"long_drives",
"social_media",
"dancing",
"hip_hop",
"photography",
"explore_city",
"social_development",
"trying_new_things"
]

opening_moves = [
    "firstQuestionText",
    "secondQuestionText",
    "thirdQuestionText",
    "fourthQuestionText",
    "fifthQuestionText",
    "sixthQuestionText",
    "seventhQuestionText",
    "eighthQuestionText",
    "ninthQuestionText",
    "tenthQuestionText",
    "eleventhQuestionText"
]

neho_purpose_options = [
    "checkCompatibilityPartnerText",
"findBestMatchText",
"clarityOnCosmicTimingText",
"otherText"
]

relationship_goals = [
    "longTermRelationshipText",
"lifePartnerText",
"funCasualDatesText",
"newFriendsText",
"stillFigureOutText"
]

person_values = [
    "ambition",
"confidence",
"playfulness",
"empathy",
"generosity",
"kindness",
"openness",
"optimism",
"sassiness",
"leadership",
"curiosity",
"gratitude",
"humility",
"loyalty",
"sarcasm",
"humour"
]

drinking_options = [
    "yesDrinkText",
"drinkSometimesText",
"rarelyDrinkText",
"noDrinkText"
]

smoking_options = [
    "smokeSometimeText",
"noSmokeText",
"yesSmokeText",
"tryingQuitText"
]

workout_options = [
    "everydayText",
"oftenText",
"sometimesText",
"neverText"
]

star_signs = [
    "ariesText",
    "leoText",
    "sagittariusText",
    "taurusText",
    "virgoText",
    "capricornText",
    "geminiText",
    "libraText",
    "aquariusText",
    "cancerText",
    "scorpioText",
    "piscesText"
]

want_kids = ["notWantsKidsText",
"openToKidsText",
"wantKidsText",
"notSureText"]

have_kids = ["haveKidsText",
"notHaveKidsText"]


def parse_dob(dob_str):
    """Parse date of birth string to day, month, year"""
    try:
        parts = dob_str.split("-")
        return {
            "year": int(parts[0]),
            "month": int(parts[1]),
            "day": int(parts[2])
        }
    except Exception as e:
        print(f"Error parsing DOB {dob_str}: {e}")
        return {"year": 2000, "month": 1, "day": 1}


def parse_birth_time(birth_time_str):
    """Parse birth time string to hour, minute, second"""
    try:
        birth_time_str = birth_time_str.strip()

        # Check if AM/PM format
        if "AM" in birth_time_str.upper() or "PM" in birth_time_str.upper():
            is_pm = "PM" in birth_time_str.upper()
            time_part = birth_time_str.upper().replace("AM", "").replace("PM", "").strip()

            parts = time_part.split(":")
            hour = int(parts[0])
            minute = int(parts[1]) if len(parts) > 1 else 0
            second = int(parts[2]) if len(parts) > 2 else 0

            # Convert to 24-hour format
            if is_pm and hour != 12:
                hour += 12
            elif not is_pm and hour == 12:
                hour = 0

            return {"hour": hour, "min": minute, "sec": second}
        else:
            # 24-hour format
            parts = birth_time_str.split(":")
            return {
                "hour": int(parts[0]),
                "min": int(parts[1]) if len(parts) > 1 else 0,
                "sec": int(parts[2]) if len(parts) > 2 else 0
            }
    except Exception as e:
        print(f"Error parsing birth time {birth_time_str}: {e}")
        return {"hour": 12, "min": 0, "sec": 0}


def generate_kundli_for_user(name, gender, dob, birth_time, place_of_birth, latitude, longitude):
    """Generate Kundli for a user"""
    try:
        # Parse DOB
        dob_parts = parse_dob(dob)

        # Parse birth time
        time_parts = parse_birth_time(birth_time)

        # Prepare kundli request
        kundli_request = {
            "name": name,
            "gender": gender.capitalize(),
            "day": dob_parts["day"],
            "month": dob_parts["month"],
            "year": dob_parts["year"],
            "hour": time_parts["hour"],
            "min": time_parts["min"],
            "sec": time_parts["sec"],
            "lat": latitude,
            "lon": longitude,
            "tzone": 5.5,  # Default to IST
            "place": place_of_birth
        }

        print(f"Generating Kundli for {name}...")
        kundli_data = getting_kundli_based_on_user_birth_data(kundli_request)

        if kundli_data:
            print(f"✓ Kundli generated successfully for {name}")
            return kundli_data
        else:
            print(f"✗ Failed to generate Kundli for {name}")
            return {}

    except Exception as e:
        print(f"Error generating Kundli for {name}: {e}")
        return {}


for var in range(40):
    username = random.choice(boys_usernames)
    photo_urls = random.sample(male_images, 3)
    birth_mapping = random.choice(all_pob)

    # User basic info
    name = username.replace("_", " ")
    gender = "male"
    dob = random.choice(all_dates)
    birth_time = random.choice(all_birth_time)
    place_of_birth = birth_mapping.get("pob")
    place_birth_latitude = birth_mapping.get("pob_latitude")
    place_birth_longitude = birth_mapping.get("pob_longitude")

    # Generate Kundli for this user
    kundli_data = generate_kundli_for_user(
        name=name,
        gender=gender,
        dob=dob,
        birth_time=birth_time,
        place_of_birth=place_of_birth,
        latitude=place_birth_latitude,
        longitude=place_birth_longitude
    )

    mapping_dict = {
        "name": name,
        "email": f"{username}@gmail.com",
        "username": username,
        "full_name": "",
        "profile_picture": photo_urls[0],
        "gender": gender,
        "dob": dob,
        "date_of_birth": None,
        "place_of_birth": place_of_birth,
        "place_birth_latitude": place_birth_latitude,
        "place_birth_longitude": place_birth_longitude,
        "birth_time": birth_time,
        "height": random.randint(150, 170),
        "bio": random.choice(all_bio),
        "reason_for_joining": random.choice(neho_purpose_options),
        "preferred_meeting_gender": ["female"],
        "preferred_distance_km": 10,
        "distance_anywhere": False,
        "relationship_goal": random.sample(relationship_goals, 2),
        "interests": random.sample(interests, 5),
        "values_in_person": random.sample(person_values, 4),
        "lifestyle": {"drinking": random.choice(drinking_options), "smoking": random.choice(smoking_options), "workout": random.choice(workout_options), "star_sign": random.choice(star_signs)},
        "family": {"have_kids": random.choice(have_kids), "want_kids": random.choice(want_kids)},
        "photos_url": photo_urls,
        "preferred_opening": random.choice(opening_moves),
        "location": None,
        "language": ["English", "Hindi"],
        "religion": "Hindu",
        "work": {},
        "education": {},
        "current_location": {"location": birth_mapping.get("pob"), "latitude": birth_mapping.get("pob_latitude"), "longitude": birth_mapping.get("pob_longitude")},
        "how_much_profile_completed": 90,
        "boost_count": 0,
        "streak_count": 0,
        "plan_details": {
            "plan_name": "Premium Monthly",
            "plan_type": "premium",
            "start_date": "2024-01-01",
            "end_date": "2024-02-01",
            "is_active": True
        },
        "kundli": kundli_data,
        "auth_provider": "email",
        "provider_id": None,
        "hashed_password": "$argon2id$v=19$m=65536,t=3,p=4$qjXmfE+JkRJCiJGyltIaAw$E9aZHxyQrv/G3lmfHeWFMTe7YKPJsdo5VWs+NNpit40",
        "is_active": True,
        "is_verified": True,
        "is_premium": False,
        "profile_completed": True,
        "created_at": {
            "$date": "2025-12-05T11:48:22.755Z"
        },
        "updated_at": {
            "$date": "2025-12-17T11:25:47.490Z"
        },
        "last_login": {
            "$date": "2025-12-17T11:25:47.490Z"
        },
        "notification_settings": [
            {
              "notification_id": "69396dd46271f861008bb774",
              "name": "new_messages",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": True
              }
            },
            {
              "notification_id": "69396dd46271f861008bb775",
              "name": "new_admires",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb776",
              "name": "new_matches",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb777",
              "name": "expiring_matches",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb778",
              "name": "profile_tips",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb779",
              "name": "daily_reward_reminders",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb77a",
              "name": "bonus_reward_drops",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb77b",
              "name": "milestone_rewards",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb77c",
              "name": "free_boosts_or_gifts",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb77d",
              "name": "purchase_confirmations",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb77e",
              "name": "subscription_activation",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb77f",
              "name": "subscription_renewal_reminders",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb780",
              "name": "renewal_success_failed_renewal",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb781",
              "name": "payment_method_issues",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb782",
              "name": "invoice_or_receipt_emails",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb783",
              "name": "offer_alerts",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb784",
              "name": "refund_confirmations",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb785",
              "name": "price_change_notices",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb786",
              "name": "app_updates",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb787",
              "name": "feature_announcements",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb788",
              "name": "safety_alerts",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            },
            {
              "notification_id": "69396dd46271f861008bb789",
              "name": "login_alerts",
              "settings": {
                "push_notifications": True,
                "in_app_notifications": False
              }
            }
          ],
        "compliment_count": 5,
        "continues_strike_count": 0
    }

    # Insert user into database
    if kundli_data:
        result = coll.insert_one(mapping_dict)
        print(f"✓ User {var + 1}/40: {name} inserted with ID: {result.inserted_id}")

    # Add a small delay to avoid overwhelming the API
    time.sleep(1)

