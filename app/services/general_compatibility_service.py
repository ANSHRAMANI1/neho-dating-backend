"""
General Compatibility Scoring Service

This service calculates compatibility scores based on user profile data:
- Height preferences
- Bio similarity
- Reason for joining
- Relationship goals
- Interests overlap
- Values alignment
- Lifestyle compatibility
- Family goals compatibility
"""

from typing import Dict, Any, List, Optional


class GeneralCompatibilityService:
    """Service to calculate general compatibility score between two users"""

    # Weight distribution for different factors (total = 100)
    WEIGHTS = {
        "relationship_goal": 20,      # Most important
        "interests": 15,               # Very important
        "values_in_person": 15,        # Very important
        "lifestyle": 12,               # Important
        "family": 10,                  # Important
        "language": 8,                 # Important - NEW
        "religion": 8,                 # Important - NEW
        "education": 5,                # Moderate - NEW
        "height": 4,                   # Less important
        "reason_for_joining": 3        # Less important
    }
    
    @staticmethod
    def calculate_list_overlap_score(list1: List[str], list2: List[str]) -> float:
        """
        Calculate overlap score between two lists
        Returns percentage of overlap (0-100)
        """
        if not list1 or not list2:
            return 50.0  # Neutral score if either list is empty
        
        set1 = set([item.lower().strip() for item in list1])
        set2 = set([item.lower().strip() for item in list2])
        
        if not set1 or not set2:
            return 50.0
        
        # Calculate Jaccard similarity
        intersection = len(set1.intersection(set2))
        union = len(set1.union(set2))
        
        if union == 0:
            return 50.0
        
        similarity = (intersection / union) * 100
        return round(similarity, 2)
    
    @staticmethod
    def calculate_relationship_goal_score(goals1: List[str], goals2: List[str]) -> float:
        """
        Calculate relationship goal compatibility
        Higher score if goals overlap
        """
        return GeneralCompatibilityService.calculate_list_overlap_score(goals1, goals2)
    
    @staticmethod
    def calculate_interests_score(interests1: List[str], interests2: List[str]) -> float:
        """
        Calculate interests compatibility
        Higher score for more common interests
        """
        return GeneralCompatibilityService.calculate_list_overlap_score(interests1, interests2)
    
    @staticmethod
    def calculate_values_score(values1: List[str], values2: List[str]) -> float:
        """
        Calculate values compatibility
        Higher score for aligned values
        """
        return GeneralCompatibilityService.calculate_list_overlap_score(values1, values2)
    
    @staticmethod
    def calculate_lifestyle_score(lifestyle1: Optional[Dict], lifestyle2: Optional[Dict]) -> float:
        """
        Calculate lifestyle compatibility
        Compares: drinking, smoking, workout habits
        """
        if not lifestyle1 or not lifestyle2:
            return 50.0  # Neutral if data missing
        
        score = 0.0
        factors_compared = 0
        
        # Compare drinking habits
        if lifestyle1.get("drinking") and lifestyle2.get("drinking"):
            drinking1 = lifestyle1["drinking"].lower()
            drinking2 = lifestyle2["drinking"].lower()
            
            if drinking1 == drinking2:
                score += 100
            elif (drinking1 in ["never", "rarely"] and drinking2 in ["never", "rarely"]) or \
                 (drinking1 in ["socially", "regularly"] and drinking2 in ["socially", "regularly"]):
                score += 70
            else:
                score += 30
            
            factors_compared += 1
        
        # Compare smoking habits
        if lifestyle1.get("smoking") and lifestyle2.get("smoking"):
            smoking1 = lifestyle1["smoking"].lower()
            smoking2 = lifestyle2["smoking"].lower()
            
            if smoking1 == smoking2:
                score += 100
            elif (smoking1 in ["never", "rarely"] and smoking2 in ["never", "rarely"]) or \
                 (smoking1 in ["socially", "regularly"] and smoking2 in ["socially", "regularly"]):
                score += 70
            else:
                score += 30
            
            factors_compared += 1
        
        # Compare workout habits
        if lifestyle1.get("workout") and lifestyle2.get("workout"):
            workout1 = lifestyle1["workout"].lower()
            workout2 = lifestyle2["workout"].lower()
            
            if workout1 == workout2:
                score += 100
            elif (workout1 in ["never", "rarely"] and workout2 in ["never", "rarely"]) or \
                 (workout1 in ["regularly", "daily"] and workout2 in ["regularly", "daily"]):
                score += 70
            else:
                score += 50
            
            factors_compared += 1
        
        if factors_compared == 0:
            return 50.0
        
        return round(score / factors_compared, 2)
    
    @staticmethod
    def calculate_family_score(family1: Optional[Dict], family2: Optional[Dict]) -> float:
        """
        Calculate family goals compatibility
        Compares: have_kids, want_kids
        """
        if not family1 or not family2:
            return 50.0  # Neutral if data missing
        
        score = 0.0
        factors_compared = 0
        
        # Compare want_kids
        if family1.get("want_kids") and family2.get("want_kids"):
            want_kids1 = family1["want_kids"].lower()
            want_kids2 = family2["want_kids"].lower()
            
            if want_kids1 == want_kids2:
                score += 100
            elif (want_kids1 in ["yes", "maybe"] and want_kids2 in ["yes", "maybe"]) or \
                 (want_kids1 in ["no", "not sure"] and want_kids2 in ["no", "not sure"]):
                score += 60
            else:
                score += 20
            
            factors_compared += 1
        
        # Compare have_kids
        if family1.get("have_kids") and family2.get("have_kids"):
            have_kids1 = family1["have_kids"].lower()
            have_kids2 = family2["have_kids"].lower()
            
            if have_kids1 == have_kids2:
                score += 100
            else:
                score += 50  # Different but not necessarily incompatible
            
            factors_compared += 1
        
        if factors_compared == 0:
            return 50.0
        
        return round(score / factors_compared, 2)
    
    @staticmethod
    def calculate_height_score(height1: Optional[str], height2: Optional[str], gender1: str, gender2: str) -> float:
        """
        Calculate height compatibility
        Generally considers traditional preferences but not strictly
        """
        if not height1 or not height2:
            return 50.0  # Neutral if data missing
        
        try:
            # Parse height (assuming format like "5'10\"" or "170 cm")
            # For simplicity, we'll just check if they provided height
            # In production, you'd parse and compare actual heights
            return 75.0  # Moderate positive score if both provided height
        except:
            return 50.0
    
    @staticmethod
    def calculate_reason_for_joining_score(reason1: Optional[str], reason2: Optional[str]) -> float:
        """
        Calculate reason for joining compatibility
        Simple text similarity check
        """
        if not reason1 or not reason2:
            return 50.0  # Neutral if data missing

        reason1_lower = reason1.lower()
        reason2_lower = reason2.lower()

        # Check for common keywords
        serious_keywords = ["serious", "long-term", "marriage", "committed", "relationship"]
        casual_keywords = ["casual", "fun", "friends", "explore", "new people"]

        reason1_serious = any(keyword in reason1_lower for keyword in serious_keywords)
        reason2_serious = any(keyword in reason2_lower for keyword in serious_keywords)

        reason1_casual = any(keyword in reason1_lower for keyword in casual_keywords)
        reason2_casual = any(keyword in reason2_lower for keyword in casual_keywords)

        if (reason1_serious and reason2_serious) or (reason1_casual and reason2_casual):
            return 80.0
        elif (reason1_serious and reason2_casual) or (reason1_casual and reason2_serious):
            return 30.0
        else:
            return 50.0

    @staticmethod
    def calculate_language_score(languages1: Optional[List[str]], languages2: Optional[List[str]]) -> float:
        """
        Calculate language compatibility
        Higher score for common languages
        """
        if not languages1 or not languages2:
            return 50.0  # Neutral if data missing

        return GeneralCompatibilityService.calculate_list_overlap_score(languages1, languages2)

    @staticmethod
    def calculate_religion_score(religion1: Optional[str], religion2: Optional[str]) -> float:
        """
        Calculate religion compatibility
        Same religion = high score, different = moderate score (not necessarily incompatible)
        """
        if not religion1 or not religion2:
            return 50.0  # Neutral if data missing

        religion1_lower = religion1.lower().strip()
        religion2_lower = religion2.lower().strip()

        if religion1_lower == religion2_lower:
            return 100.0  # Same religion
        else:
            return 60.0  # Different religion but not necessarily incompatible

    @staticmethod
    def calculate_education_score(education1: Optional[Dict], education2: Optional[Dict]) -> float:
        """
        Calculate education compatibility
        Considers college name and passing year proximity
        """
        if not education1 or not education2:
            return 50.0  # Neutral if data missing

        score = 0.0
        factors_compared = 0

        # Check if both have college education
        college1 = education1.get("college_name")
        college2 = education2.get("college_name")

        if college1 and college2:
            # Same college = higher score
            if college1.lower().strip() == college2.lower().strip():
                score += 100
            else:
                score += 70  # Different colleges but both educated
            factors_compared += 1

        # Check passing year proximity (similar age/generation)
        year1 = education1.get("passing_year")
        year2 = education2.get("passing_year")

        if year1 and year2:
            try:
                year1_int = int(year1)
                year2_int = int(year2)
                year_diff = abs(year1_int - year2_int)

                if year_diff == 0:
                    score += 100  # Same year
                elif year_diff <= 2:
                    score += 85   # Within 2 years
                elif year_diff <= 5:
                    score += 70   # Within 5 years
                else:
                    score += 50   # More than 5 years apart

                factors_compared += 1
            except:
                pass

        if factors_compared == 0:
            return 50.0

        return round(score / factors_compared, 2)
    
    @staticmethod
    def calculate_general_compatibility(user1: Dict[str, Any], user2: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate overall general compatibility score between two users

        Args:
            user1: First user's profile data
            user2: Second user's profile data

        Returns:
            Dictionary with breakdown and total score (0-100)
        """
        breakdown = {}

        # Calculate individual scores
        breakdown["relationship_goal"] = GeneralCompatibilityService.calculate_relationship_goal_score(
            user1.get("relationship_goal", []),
            user2.get("relationship_goal", [])
        )

        breakdown["interests"] = GeneralCompatibilityService.calculate_interests_score(
            user1.get("interests", []),
            user2.get("interests", [])
        )

        breakdown["values_in_person"] = GeneralCompatibilityService.calculate_values_score(
            user1.get("values_in_person", []),
            user2.get("values_in_person", [])
        )

        breakdown["lifestyle"] = GeneralCompatibilityService.calculate_lifestyle_score(
            user1.get("lifestyle"),
            user2.get("lifestyle")
        )

        breakdown["family"] = GeneralCompatibilityService.calculate_family_score(
            user1.get("family"),
            user2.get("family")
        )

        breakdown["language"] = GeneralCompatibilityService.calculate_language_score(
            user1.get("language", []),
            user2.get("language", [])
        )

        breakdown["religion"] = GeneralCompatibilityService.calculate_religion_score(
            user1.get("religion"),
            user2.get("religion")
        )

        breakdown["education"] = GeneralCompatibilityService.calculate_education_score(
            user1.get("education"),
            user2.get("education")
        )

        breakdown["height"] = GeneralCompatibilityService.calculate_height_score(
            user1.get("height"),
            user2.get("height"),
            user1.get("gender", ""),
            user2.get("gender", "")
        )

        breakdown["reason_for_joining"] = GeneralCompatibilityService.calculate_reason_for_joining_score(
            user1.get("reason_for_joining"),
            user2.get("reason_for_joining")
        )

        # Calculate weighted total score
        total_score = 0.0
        for factor, weight in GeneralCompatibilityService.WEIGHTS.items():
            factor_score = breakdown.get(factor, 50.0)
            weighted_score = (factor_score * weight) / 100
            total_score += weighted_score

        return {
            "total_score": round(total_score, 2),
            "breakdown": breakdown,
            "weights": GeneralCompatibilityService.WEIGHTS
        }

