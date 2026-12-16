"""Distance helpers for "events near me" and place search."""
from math import asin, cos, radians, sin, sqrt

# Approximate city centres (lat, lng). Used when a venue has no exact coordinates.
CITY_COORDS = {
    "bengaluru": (12.9716, 77.5946), "mysuru": (12.2958, 76.6394), "mangaluru": (12.9141, 74.8560),
    "udupi": (13.3409, 74.7421), "kundapur": (13.6231, 74.6933), "malpe": (13.3496, 74.7049),
    "karwar": (14.8137, 74.1290), "sirsi": (14.6197, 74.8354), "gokarna": (14.5479, 74.3188),
    "hubballi": (15.3647, 75.1240), "dharwad": (15.4589, 75.0078), "belagavi": (15.8497, 74.4977),
    "kalaburagi": (17.3297, 76.8343), "ballari": (15.1394, 76.9214), "hampi": (15.3350, 76.4600),
    "shivamogga": (13.9299, 75.5681), "hassan": (13.0068, 76.1004), "tumakuru": (13.3379, 77.1173),
    "davangere": (14.4644, 75.9218), "chikkamagaluru": (13.3161, 75.7720), "madikeri": (12.4244, 75.7382),
    "chennai": (13.0827, 80.2707), "coimbatore": (11.0168, 76.9558), "madurai": (9.9252, 78.1198),
    "kanchipuram": (12.8342, 79.7036), "thanjavur": (10.7870, 79.1378), "rameswaram": (9.2876, 79.3129),
    "hyderabad": (17.3850, 78.4867), "visakhapatnam": (17.6868, 83.2185), "vijayawada": (16.5062, 80.6480),
    "tirupati": (13.6288, 79.4192), "kochi": (9.9312, 76.2673), "thiruvananthapuram": (8.5241, 76.9366),
    "kozhikode": (11.2588, 75.7804), "thrissur": (10.5276, 76.2144),
    "mumbai": (19.0760, 72.8777), "pune": (18.5204, 73.8567), "nashik": (19.9975, 73.7898),
    "nagpur": (21.1458, 79.0882), "goa": (15.4909, 73.8278),
    "delhi": (28.6139, 77.2090), "gurugram": (28.4595, 77.0266), "jaipur": (26.9124, 75.7873),
    "udaipur": (24.5854, 73.7125), "jodhpur": (26.2389, 73.0243), "pushkar": (26.4899, 74.5511),
    "ahmedabad": (23.0225, 72.5714), "surat": (21.1702, 72.8311), "vadodara": (22.3072, 73.1812),
    "bhopal": (23.2599, 77.4126), "indore": (22.7196, 75.8577), "ujjain": (23.1765, 75.7885),
    "lucknow": (26.8467, 80.9462), "varanasi": (25.3176, 82.9739), "prayagraj": (25.4358, 81.8463),
    "ayodhya": (26.7922, 82.1998), "agra": (27.1767, 78.0081), "mathura": (27.4924, 77.6737),
    "kolkata": (22.5726, 88.3639), "bhubaneswar": (20.2961, 85.8245), "puri": (19.8135, 85.8312),
    "patna": (25.5941, 85.1376), "ranchi": (23.3441, 85.3096), "guwahati": (26.1445, 91.7362),
    "chandigarh": (30.7333, 76.7794), "amritsar": (31.6340, 74.8723), "dehradun": (30.3165, 78.0322),
    "haridwar": (29.9457, 78.1642), "rishikesh": (30.0869, 78.2676), "shimla": (31.1048, 77.1734),
    "srinagar": (34.0837, 74.7973),
}

# Old or alternate spellings people type.
ALIASES = {
    "bangalore": "bengaluru", "mysore": "mysuru", "mangalore": "mangaluru", "belgaum": "belagavi",
    "hubli": "hubballi", "gulbarga": "kalaburagi", "bellary": "ballari", "shimoga": "shivamogga",
    "bombay": "mumbai", "madras": "chennai", "calcutta": "kolkata", "trivandrum": "thiruvananthapuram",
    "cochin": "kochi", "calicut": "kozhikode", "poona": "pune", "benares": "varanasi",
    "banaras": "varanasi", "allahabad": "prayagraj", "panaji": "goa", "panjim": "goa",
    "vizag": "visakhapatnam", "kundapura": "kundapur", "udipi": "udupi", "gurgaon": "gurugram",
    "new delhi": "delhi",
}


def haversine_km(lat1, lng1, lat2, lng2):
    """Straight-line distance between two points on Earth, in km."""
    p1, p2 = radians(lat1), radians(lat2)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lng2 - lng1) / 2) ** 2
    return 2 * 6371.0088 * asin(sqrt(a))


def city_point(city):
    if not city:
        return None
    key = city.strip().lower()
    return CITY_COORDS.get(ALIASES.get(key, key))


def venue_point(venue):
    """Exact coordinates if the venue has them, otherwise the centre of its city."""
    if venue is None:
        return None
    if venue.latitude is not None and venue.longitude is not None:
        return float(venue.latitude), float(venue.longitude)
    return city_point(venue.city)