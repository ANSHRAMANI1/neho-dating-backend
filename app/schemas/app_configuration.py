from pydantic import BaseModel, Field
from typing import Optional


class AppConfigurationData(BaseModel):
    """App configuration data schema"""
    app_current_version: str = Field(..., description="Current app version")
    last_supported_version: str = Field(..., description="Last supported app version")
    maintenance: bool = Field(..., description="Maintenance mode flag")
    maintenance_message: Optional[str] = Field(None, description="Maintenance message")
    ios_current_version: str = Field(..., description="Current iOS app version")
    ios_last_supported_version: str = Field(..., description="Last supported iOS app version")
    terms_condition_url: Optional[str] = Field(None, description="Terms and conditions URL")
    privacy_policy_url: Optional[str] = Field(None, description="Privacy policy URL")

    class Config:
        json_schema_extra = {
            "example": {
                "app_current_version": "1.0.0",
                "last_supported_version": "0.9.0",
                "maintenance": False,
                "maintenance_message": None,
                "ios_current_version": "1.0.0",
                "ios_last_supported_version": "0.9.0",
                "terms_condition_url": "https://example.com/terms",
                "privacy_policy_url": "https://example.com/privacy"
            }
        }


class UpdateAppConfigurationRequest(BaseModel):
    """Request schema for updating app configuration"""
    app_current_version: Optional[str] = Field(None, description="Current app version (e.g., '1.2.0')")
    last_supported_version: Optional[str] = Field(None, description="Last supported app version (e.g., '1.0.0')")
    maintenance: Optional[bool] = Field(None, description="Maintenance mode flag")
    maintenance_message: Optional[str] = Field(None, description="Maintenance message to display to users"),
    ios_current_version: Optional[str] = Field(None, description="Current iOS app version (e.g., '1.2.0')")
    ios_last_supported_version: Optional[str] = Field(None, description="Last supported iOS app version (e.g., '1.0.0')")
    terms_condition_url: Optional[str] = Field(None, description="Terms and conditions URL")
    privacy_policy_url: Optional[str] = Field(None, description="Privacy policy URL")

    class Config:
        json_schema_extra = {
            "example": {
                "app_current_version": "1.2.0",
                "last_supported_version": "1.0.0",
                "maintenance": True,
                "maintenance_message": "We are performing scheduled maintenance. Please check back in 30 minutes.",
                "ios_current_version": "1.2.0",
                "ios_last_supported_version": "1.0.0",
                "terms_condition_url": "https://example.com/terms",
                "privacy_policy_url": "https://example.com/privacy"
            }
        }


class UpdateAppConfigurationResponse(BaseModel):
    """Response schema for updating app configuration"""
    status_code: int
    message: str
    app_configuration: AppConfigurationData

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "App configuration updated successfully",
                "app_configuration": {
                    "app_current_version": "1.2.0",
                    "last_supported_version": "1.0.0",
                    "maintenance": True,
                    "maintenance_message": "We are performing scheduled maintenance. Please check back in 30 minutes.",
                    "ios_current_version": "1.2.0",
                    "ios_last_supported_version": "1.0.0",
                    "terms_condition_url": "https://example.com/terms",
                    "privacy_policy_url": "https://example.com/privacy"
                }
            }
        }

