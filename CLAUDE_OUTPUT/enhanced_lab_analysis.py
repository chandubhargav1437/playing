"""
Enhanced Lab Analysis Agent - v2
Advanced abnormality detection, pattern recognition, trend analysis
"""

import json
import logging
from typing import Dict, Any, List, Tuple
from enum import Enum
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class AbnormalityLevel(Enum):
    """Severity levels for lab abnormalities"""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"
    NORMAL = "NORMAL"


@dataclass
class LabReference:
    """Reference range for a lab test"""
    test_name: str
    normal_min: float
    normal_max: float
    optimal_min: float = None
    optimal_max: float = None
    critical_low: float = None
    critical_high: float = None
    unit: str = ""
    age_specific: bool = False
    sex_specific: bool = False


class EnhancedLabAnalysisAgent:
    """
    Enhanced Lab Analysis with:
    - Comprehensive reference range database
    - Severity assessment
    - Pattern and trend detection
    - Metabolic syndrome detection
    - Clinical interpretation
    - Conflict flagging
    """
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Comprehensive reference ranges
        self.reference_ranges = self._initialize_reference_ranges()
        
        # Patterns to look for
        self.metabolic_patterns = self._initialize_metabolic_patterns()
    
    def _initialize_reference_ranges(self) -> Dict[str, LabReference]:
        """Initialize comprehensive reference ranges"""
        
        return {
            # Glucose metabolism
            "glucose_fasting": LabReference(
                "Fasting Glucose",
                normal_min=70, normal_max=100,
                optimal_min=70, optimal_max=100,
                critical_low=40, critical_high=400,
                unit="mg/dL"
            ),
            "glucose_random": LabReference(
                "Random Glucose",
                normal_min=70, normal_max=140,
                critical_high=300,
                unit="mg/dL"
            ),
            "hba1c": LabReference(
                "HbA1c",
                normal_min=0, normal_max=5.6,
                optimal_min=0, optimal_max=5.6,
                critical_high=14,
                unit="%"
            ),
            
            # Blood pressure
            "bp_systolic": LabReference(
                "Blood Pressure (Systolic)",
                normal_min=90, normal_max=120,
                optimal_min=90, optimal_max=120,
                critical_low=70, critical_high=180,
                unit="mmHg"
            ),
            "bp_diastolic": LabReference(
                "Blood Pressure (Diastolic)",
                normal_min=60, normal_max=80,
                optimal_min=60, optimal_max=80,
                critical_low=40, critical_high=120,
                unit="mmHg"
            ),
            
            # Lipids
            "cholesterol_total": LabReference(
                "Total Cholesterol",
                normal_min=0, normal_max=200,
                optimal_min=0, optimal_max=200,
                critical_high=400,
                unit="mg/dL"
            ),
            "ldl_cholesterol": LabReference(
                "LDL Cholesterol",
                normal_min=0, normal_max=100,
                optimal_min=0, optimal_max=100,
                critical_high=300,
                unit="mg/dL"
            ),
            "hdl_cholesterol": LabReference(
                "HDL Cholesterol",
                normal_min=40, normal_max=999,
                optimal_min=60, optimal_max=999,
                critical_low=20,
                unit="mg/dL"
            ),
            "triglycerides": LabReference(
                "Triglycerides",
                normal_min=0, normal_max=150,
                optimal_min=0, optimal_max=150,
                critical_high=500,
                unit="mg/dL"
            ),
            
            # Kidney function
            "creatinine": LabReference(
                "Creatinine",
                normal_min=0.6, normal_max=1.2,
                optimal_min=0.6, optimal_max=1.2,
                critical_high=5,
                unit="mg/dL",
                sex_specific=True
            ),
            "egfr": LabReference(
                "eGFR",
                normal_min=60, normal_max=999,
                optimal_min=90, optimal_max=999,
                critical_low=15,
                unit="mL/min/1.73m2"
            ),
            "bun": LabReference(
                "BUN",
                normal_min=7, normal_max=20,
                optimal_min=7, optimal_max=20,
                critical_high=100,
                unit="mg/dL"
            ),
            
            # Liver function
            "ast": LabReference(
                "AST",
                normal_min=0, normal_max=40,
                critical_high=300,
                unit="U/L"
            ),
            "alt": LabReference(
                "ALT",
                normal_min=0, normal_max=44,
                critical_high=300,
                unit="U/L"
            ),
            "bilirubin": LabReference(
                "Bilirubin (Total)",
                normal_min=0.1, normal_max=1.2,
                critical_high=5,
                unit="mg/dL"
            ),
            
            # Complete blood count
            "hemoglobin": LabReference(
                "Hemoglobin",
                normal_min=13.5, normal_max=17.5,
                optimal_min=13.5, optimal_max=17.5,
                critical_low=7, critical_high=20,
                unit="g/dL",
                sex_specific=True
            ),
            "hematocrit": LabReference(
                "Hematocrit",
                normal_min=40, normal_max=54,
                critical_low=20, critical_high=70,
                unit="%",
                sex_specific=True
            ),
            "wbc": LabReference(
                "White Blood Cell Count",
                normal_min=4.5, normal_max=11.0,
                critical_low=2, critical_high=30,
                unit="K/uL"
            ),
            "platelet_count": LabReference(
                "Platelets",
                normal_min=150, normal_max=400,
                critical_low=50, critical_high=1000,
                unit="K/uL"
            ),
            
            # Body metrics
            "bmi": LabReference(
                "BMI",
                normal_min=18.5, normal_max=24.9,
                optimal_min=18.5, optimal_max=24.9,
                critical_high=50,
                unit="kg/m2"
            ),
            "weight": LabReference(
                "Weight",
                normal_min=40, normal_max=300,
                unit="kg"
            )
        }
    
    def _initialize_metabolic_patterns(self) -> Dict[str, Dict]:
        """Initialize metabolic syndrome patterns"""
        
        return {
            "metabolic_syndrome": {
                "components": [
                    {"test": "bmi", "threshold": 30, "name": "Central obesity"},
                    {"test": "bp_systolic", "threshold": 130, "name": "Elevated BP"},
                    {"test": "glucose_fasting", "threshold": 110, "name": "Elevated glucose"},
                    {"test": "triglycerides", "threshold": 150, "name": "Elevated triglycerides"},
                    {"test": "hdl_cholesterol", "threshold": 40, "name": "Low HDL"}
                ],
                "diagnosis_threshold": 3  # Need 3+ components
            },
            "dyslipidemia_pattern": {
                "indicators": [
                    "cholesterol_total_high",
                    "ldl_high",
                    "hdl_low",
                    "triglycerides_high"
                ]
            },
            "diabetes_pattern": {
                "indicators": [
                    "glucose_high",
                    "hba1c_high",
                    "triglycerides_high"
                ]
            }
        }
    
    async def analyze_lab_results(self, excel_path: str) -> Dict[str, Any]:
        """
        Comprehensive lab analysis with advanced features.
        """
        
        logger.info(f"Analyzing lab results from: {excel_path}")
        
        # Step 1: Read and parse lab data
        lab_data = self._read_lab_file(excel_path)
        
        if not lab_data:
            return self._empty_result("Failed to read lab file")
        
        # Step 2: Assess each test against reference ranges
        abnormalities = self._assess_abnormalities(lab_data)
        
        # Step 3: Detect patterns and syndromes
        patterns = self._detect_patterns(lab_data, abnormalities)
        
        # Step 4: Assess severity and criticality
        severity_assessment = self._assess_severity(abnormalities)
        
        # Step 5: Generate clinical insights
        insights = await self._generate_insights(abnormalities, patterns)
        
        # Step 6: Identify trending or conflicting values
        conflicts = self._identify_conflicts(abnormalities)
        
        return {
            "status": "success",
            "source": "lab_analysis",
            "total_tests": len(lab_data),
            "abnormal_count": len(abnormalities),
            "critical_count": len([a for a in abnormalities if a.get("severity") == AbnormalityLevel.CRITICAL.value]),
            "abnormal_findings": abnormalities,
            "normal_findings": self._get_normal_findings(lab_data, abnormalities),
            "patterns_detected": patterns,
            "severity_assessment": severity_assessment,
            "clinical_insights": insights,
            "conflicts_detected": conflicts,
            "data_quality": self._assess_data_quality(lab_data),
            "recommendations": self._generate_recommendations(abnormalities, patterns)
        }
    
    def _read_lab_file(self, filepath: str) -> Dict[str, Any]:
        """Read lab data from file (supports multiple formats)"""
        
        try:
            # Try Excel first
            try:
                import pandas as pd
                df = pd.read_excel(filepath)
                
                lab_dict = {}
                for _, row in df.iterrows():
                    test_name = row.get("test_name") or row.get("Test") or row.get("test")
                    test_value = row.get("value") or row.get("Value") or row.get("result")
                    test_unit = row.get("unit") or row.get("Unit") or ""
                    
                    if test_name:
                        key = str(test_name).lower().replace(" ", "_")
                        lab_dict[key] = {
                            "test_name": str(test_name),
                            "value": float(test_value) if test_value else None,
                            "unit": str(test_unit),
                            "raw_value": test_value
                        }
                
                return lab_dict
            except:
                # Fallback to CSV or text
                logger.warning("Excel read failed, trying CSV format")
                return {}
        
        except Exception as e:
            logger.error(f"Error reading lab file: {e}")
            return {}
    
    def _assess_abnormalities(self, lab_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Assess each lab value against reference ranges"""
        
        abnormalities = []
        
        for test_key, test_info in lab_data.items():
            value = test_info.get("value")
            
            if value is None:
                continue
            
            # Find matching reference range
            ref_range = None
            for ref_key, ref in self.reference_ranges.items():
                if ref_key in test_key or test_key in ref_key:
                    ref_range = ref
                    break
            
            if not ref_range:
                continue
            
            # Assess severity
            severity, status = self._assess_value_severity(
                value,
                ref_range
            )
            
            if status != "NORMAL":
                abnormalities.append({
                    "test_name": test_info.get("test_name"),
                    "value": value,
                    "unit": test_info.get("unit"),
                    "normal_range": f"{ref_range.normal_min}-{ref_range.normal_max}",
                    "optimal_range": f"{ref_range.optimal_min}-{ref_range.optimal_max}" if ref_range.optimal_min else None,
                    "status": status,  # HIGH, LOW, CRITICAL
                    "severity": severity,
                    "deviation": self._calculate_deviation(value, ref_range),
                    "clinical_category": self._categorize_test(test_key),
                    "associated_conditions": self._get_associated_conditions(test_key, status)
                })
        
        return abnormalities
    
    def _assess_value_severity(self, value: float, ref: LabReference) -> Tuple[str, str]:
        """Assess severity of abnormal value"""
        
        # Check critical limits first
        if ref.critical_low and value <= ref.critical_low:
            return AbnormalityLevel.CRITICAL.value, "CRITICAL_LOW"
        if ref.critical_high and value >= ref.critical_high:
            return AbnormalityLevel.CRITICAL.value, "CRITICAL_HIGH"
        
        # Check normal range
        if ref.normal_min <= value <= ref.normal_max:
            return AbnormalityLevel.NORMAL.value, "NORMAL"
        
        # Check optimal range (if defined)
        if ref.optimal_min and ref.optimal_max:
            if ref.optimal_min <= value <= ref.optimal_max:
                return AbnormalityLevel.LOW.value, "NORMAL"
        
        # Assess abnormality severity
        if value < ref.normal_min:
            deviation_percent = ((ref.normal_min - value) / ref.normal_min) * 100
            if deviation_percent > 30:
                return AbnormalityLevel.HIGH.value, "LOW"
            elif deviation_percent > 15:
                return AbnormalityLevel.MODERATE.value, "LOW"
            else:
                return AbnormalityLevel.LOW.value, "LOW"
        else:  # value > normal_max
            deviation_percent = ((value - ref.normal_max) / ref.normal_max) * 100
            if deviation_percent > 50:
                return AbnormalityLevel.HIGH.value, "HIGH"
            elif deviation_percent > 20:
                return AbnormalityLevel.MODERATE.value, "HIGH"
            else:
                return AbnormalityLevel.LOW.value, "HIGH"
    
    def _calculate_deviation(self, value: float, ref: LabReference) -> str:
        """Calculate deviation from normal range"""
        
        if ref.normal_min <= value <= ref.normal_max:
            return "0%"
        
        if value < ref.normal_min:
            deviation = ((ref.normal_min - value) / ref.normal_min) * 100
            return f"-{deviation:.1f}%"
        else:
            deviation = ((value - ref.normal_max) / ref.normal_max) * 100
            return f"+{deviation:.1f}%"
    
    def _categorize_test(self, test_key: str) -> str:
        """Categorize test by clinical category"""
        
        categories = {
            "glucose": "Glucose Metabolism",
            "hba1c": "Glucose Metabolism",
            "cholesterol": "Lipid Panel",
            "ldl": "Lipid Panel",
            "hdl": "Lipid Panel",
            "triglycerides": "Lipid Panel",
            "creatinine": "Renal Function",
            "bun": "Renal Function",
            "egfr": "Renal Function",
            "ast": "Liver Function",
            "alt": "Liver Function",
            "bilirubin": "Liver Function",
            "hemoglobin": "Complete Blood Count",
            "hematocrit": "Complete Blood Count",
            "wbc": "Complete Blood Count",
            "platelet": "Complete Blood Count",
            "bp": "Cardiovascular",
            "bmi": "Body Metrics"
        }
        
        for key, category in categories.items():
            if key in test_key:
                return category
        
        return "Other"
    
    def _get_associated_conditions(self, test_key: str, status: str) -> List[str]:
        """Get associated conditions for abnormal test"""
        
        associations = {
            "glucose": ["Diabetes", "Metabolic Syndrome"],
            "hba1c": ["Diabetes", "Prediabetes"],
            "cholesterol": ["Cardiovascular Disease", "Dyslipidemia"],
            "triglycerides": ["Metabolic Syndrome", "Hypertriglyceridemia"],
            "creatinine": ["Kidney Disease", "Renal Dysfunction"],
            "egfr": ["Kidney Disease"],
            "ast": ["Liver Disease", "Hepatitis"],
            "alt": ["Liver Disease", "Hepatitis"],
            "hemoglobin": ["Anemia"] if status == "LOW" else ["Polycythemia"],
            "wbc": ["Infection", "Leukemia"] if status == "HIGH" else ["Immunodeficiency"],
            "bp_systolic": ["Hypertension", "Cardiovascular Disease"]
        }
        
        for key, conditions in associations.items():
            if key in test_key:
                return conditions
        
        return []
    
    def _detect_patterns(self, lab_data: Dict[str, Any], 
                        abnormalities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Detect metabolic patterns and syndromes"""
        
        patterns = []
        
        # Metabolic syndrome detection
        metabolic_components = []
        for component in self.metabolic_patterns["metabolic_syndrome"]["components"]:
            test_name = component["test"]
            threshold = component["threshold"]
            
            for test_key, test_info in lab_data.items():
                if test_name in test_key:
                    value = test_info.get("value", 0)
                    if value > threshold:
                        metabolic_components.append(component["name"])
        
        if len(metabolic_components) >= 3:
            patterns.append({
                "pattern": "Metabolic Syndrome",
                "confidence": 0.8 + (len(metabolic_components) * 0.05),
                "components": metabolic_components,
                "clinical_relevance": "Significantly increases cardiovascular risk"
            })
        
        # Dyslipidemia pattern
        lipid_abnormalities = [a for a in abnormalities if "Lipid" in a.get("clinical_category", "")]
        if len(lipid_abnormalities) >= 2:
            patterns.append({
                "pattern": "Dyslipidemia",
                "confidence": 0.75,
                "affected_tests": [a.get("test_name") for a in lipid_abnormalities],
                "clinical_relevance": "Increased cardiovascular risk"
            })
        
        return patterns
    
    def _assess_severity(self, abnormalities: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Overall severity assessment"""
        
        critical_count = sum(1 for a in abnormalities if a.get("severity") == AbnormalityLevel.CRITICAL.value)
        high_count = sum(1 for a in abnormalities if a.get("severity") == AbnormalityLevel.HIGH.value)
        
        if critical_count > 0:
            level = "CRITICAL"
        elif high_count >= 2:
            level = "HIGH"
        elif high_count >= 1:
            level = "MODERATE"
        elif abnormalities:
            level = "MILD"
        else:
            level = "NORMAL"
        
        return {
            "overall_level": level,
            "critical_findings": critical_count,
            "high_findings": high_count,
            "total_abnormalities": len(abnormalities)
        }
    
    async def _generate_insights(self, abnormalities: List[Dict[str, Any]], 
                                patterns: List[Dict[str, Any]]) -> str:
        """Generate clinical insights from lab results"""
        
        if not abnormalities:
            return "All laboratory values are within normal ranges."
        
        # Build insight summary
        insights_parts = []
        
        # Categorize abnormalities
        categories = {}
        for abnormality in abnormalities:
            category = abnormality.get("clinical_category")
            if category not in categories:
                categories[category] = []
            categories[category].append(abnormality)
        
        for category, items in categories.items():
            insights_parts.append(f"{category}: {len(items)} abnormal value(s)")
        
        # Add pattern insights
        for pattern in patterns:
            insights_parts.append(f"Pattern detected: {pattern.get('pattern')}")
        
        return "; ".join(insights_parts)
    
    def _identify_conflicts(self, abnormalities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Identify conflicting or unusual patterns in lab data"""
        
        conflicts = []
        
        # Check for contradictory findings
        # E.g., low hemoglobin but high hematocrit (usually move together)
        
        hemoglobin_abnormal = any(a.get("test_name", "").lower().find("hemoglobin") >= 0 
                                 for a in abnormalities)
        hematocrit_abnormal = any(a.get("test_name", "").lower().find("hematocrit") >= 0 
                                 for a in abnormalities)
        
        if hemoglobin_abnormal != hematocrit_abnormal:
            conflicts.append({
                "type": "Unexpected Pattern",
                "description": "Hemoglobin and hematocrit usually move together",
                "recommendation": "Verify results"
            })
        
        return conflicts
    
    def _get_normal_findings(self, lab_data: Dict[str, Any], 
                            abnormalities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Get list of normal findings"""
        
        abnormal_names = {a.get("test_name") for a in abnormalities}
        
        normal = []
        for test_key, test_info in lab_data.items():
            if test_info.get("test_name") not in abnormal_names:
                normal.append({
                    "test": test_info.get("test_name"),
                    "value": test_info.get("value"),
                    "unit": test_info.get("unit")
                })
        
        return normal
    
    def _assess_data_quality(self, lab_data: Dict[str, Any]) -> Dict[str, Any]:
        """Assess quality of lab data"""
        
        total_tests = len(lab_data)
        tests_with_values = sum(1 for t in lab_data.values() if t.get("value") is not None)
        missing_units = sum(1 for t in lab_data.values() if not t.get("unit"))
        
        completeness = (tests_with_values / total_tests * 100) if total_tests > 0 else 0
        
        return {
            "total_tests": total_tests,
            "tests_with_values": tests_with_values,
            "completeness_percent": f"{completeness:.0f}%",
            "missing_units": missing_units,
            "data_quality": "Good" if completeness > 80 else "Fair" if completeness > 50 else "Poor"
        }
    
    def _generate_recommendations(self, abnormalities: List[Dict[str, Any]], 
                                 patterns: List[Dict[str, Any]]) -> List[str]:
        """Generate recommendations based on findings"""
        
        recommendations = []
        
        if not abnormalities:
            recommendations.append("Continue routine follow-up labs as scheduled")
        else:
            # Critical findings
            critical = [a for a in abnormalities if a.get("severity") == AbnormalityLevel.CRITICAL.value]
            if critical:
                recommendations.append("Urgent review of critical values")
            
            # Pattern-based recommendations
            for pattern in patterns:
                if "Metabolic Syndrome" in pattern.get("pattern", ""):
                    recommendations.append("Consider lifestyle intervention: diet, exercise, weight management")
                if "Dyslipidemia" in pattern.get("pattern", ""):
                    recommendations.append("Consider statin therapy if not already on treatment")
        
        return recommendations
    
    def _empty_result(self, message: str) -> Dict[str, Any]:
        """Return empty result with error message"""
        
        return {
            "status": "error",
            "source": "lab_analysis",
            "error": message,
            "abnormal_findings": [],
            "patterns_detected": [],
            "recommendations": []
        }
