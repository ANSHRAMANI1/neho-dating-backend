from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Optional, Dict, Any, Tuple
from datetime import datetime


class AppConfigurationService:
    """Service for managing app configuration"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.app_configuration_collection = db["app_version"]

    async def get_app_configuration(self) -> Optional[Dict[str, Any]]:
        """
        Get the current app configuration

        Returns:
            Dict containing app configuration or None if not found
        """
        try:
            # Get the first (and should be only) configuration document
            config = await self.app_configuration_collection.find_one()

            if config:
                # Convert ObjectId to string
                config["_id"] = str(config["_id"])

                # Return only the required fields
                return {
                    "app_current_version": config.get("app_current_version", "1.0.0"),
                    "last_supported_version": config.get("last_supported_version", "1.0.0"),
                    "maintenance": config.get("maintenance", False),
                    "maintenance_message": config.get("maintenance_message"),
                    "ios_current_version": config.get("ios_current_version", "1.0.0"),
                    "ios_last_supported_version": config.get("ios_last_supported_version", "1.0.0"),
                    "terms_condition_url": config.get("terms_condition_url"),
                    "privacy_policy_url": config.get("privacy_policy_url")
                }

            # Return default values if no configuration exists
            return {
                "app_current_version": "1.0.0",
                "last_supported_version": "1.0.0",
                "maintenance": False,
                "maintenance_message": None,
                "ios_current_version": "1.0.0",
                "ios_last_supported_version": "1.0.0",
                "terms_condition_url": None,
                "privacy_policy_url": None
            }

        except Exception as e:
            print(f"Error fetching app configuration: {e}")
            # Return default values on error
            return {
                "app_current_version": "1.0.0",
                "last_supported_version": "1.0.0",
                "maintenance": False,
                "maintenance_message": None,
                "ios_current_version": "1.0.0",
                "ios_last_supported_version": "1.0.0",
                "terms_condition_url": None,
                "privacy_policy_url": None
            }

    async def update_app_configuration(self, update_data: Dict[str, Any]) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Update app configuration

        Args:
            update_data: Dictionary containing fields to update

        Returns:
            Tuple of (success, message, updated_config)
        """
        try:
            # Validate that at least one field is provided
            if not update_data:
                return False, "No data provided for update", None

            # Add updated_at timestamp
            update_data["updated_at"] = datetime.utcnow()

            # Check if configuration exists
            existing_config = await self.app_configuration_collection.find_one()

            if existing_config:
                # Update existing configuration
                result = await self.app_configuration_collection.update_one(
                    {"_id": existing_config["_id"]},
                    {"$set": update_data}
                )

                if result.modified_count == 0 and result.matched_count == 0:
                    return False, "Failed to update app configuration", None

                # Fetch updated configuration
                updated_config = await self.app_configuration_collection.find_one({"_id": existing_config["_id"]})
            else:
                # Create new configuration if none exists
                update_data["created_at"] = datetime.utcnow()

                # Set default values for missing fields
                if "app_current_version" not in update_data:
                    update_data["app_current_version"] = "1.0.0"
                if "last_supported_version" not in update_data:
                    update_data["last_supported_version"] = "1.0.0"
                if "maintenance" not in update_data:
                    update_data["maintenance"] = False

                result = await self.app_configuration_collection.insert_one(update_data)
                updated_config = await self.app_configuration_collection.find_one({"_id": result.inserted_id})

            if updated_config:
                # Convert ObjectId to string
                updated_config["_id"] = str(updated_config["_id"])

                # Return only the required fields
                config_response = {
                    "app_current_version": updated_config.get("app_current_version", "1.0.0"),
                    "last_supported_version": updated_config.get("last_supported_version", "1.0.0"),
                    "maintenance": updated_config.get("maintenance", False),
                    "maintenance_message": updated_config.get("maintenance_message")
                }

                return True, "App configuration updated successfully", config_response

            return False, "Failed to retrieve updated configuration", None

        except Exception as e:
            print(f"Error updating app configuration: {e}")
            return False, f"Failed to update app configuration: {str(e)}", None

