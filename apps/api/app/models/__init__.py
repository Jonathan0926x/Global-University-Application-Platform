from app.database import Base
from app.models.user import User, PathwayChangeLog
from app.models.preference import UserPreference
from app.models.profile import (
    StudentProfile,
    CitizenshipRecord,
    FirstYearProfile,
    TransferProfile,
    StudentAward,
)
from app.models.enrollment import EducationalSystem, GradingSystem, EnrollmentRecord
from app.models.course import Course
from app.models.country import Country
from app.models.institution import Institution, AcademicProgram, InstitutionCost
from app.models.provenance import IngestionRun, DataProvenance, DataQualityFlag
from app.models.requirements import (
    RequirementSource,
    RequirementTemplate,
    InstitutionRequirement,
    RequirementCondition,
    Deadline,
    InstitutionApplicationFee,
    CountryQualification,
    RequirementChangeAudit,
    RequirementIssueReport,
)
from app.models.articulation import (
    CourseCatalog,
    ArticulationAgreement,
    CourseEquivalency,
)
from app.models.matching import MatchingPreference, UniversityRecommendation
from app.models.application import StandardizedTest, ExtracurricularActivity, Application, ApplicationRequirementStatus
from app.models.document import (
    Document,
    DocumentVersion,
    DocumentScanResult,
    DocumentUploadSession,
    ApplicationVaultDocument,
    DocumentExtraction,
    DocumentTranslation,
)
from app.models.counselor import CounselorConversation, CounselorMessage
from app.models.rag import ScholarshipProgram, ScholarshipEligibilityRule, RagKnowledgeChunk
from app.models.credentials import GradeConversionRule, CredentialRecognitionRule
from app.models.routing import (
    ApplicationRoute,
    ApplicationRouteAudit,
    ApplicationStatusHistory,
    ApplicationSubmissionEvidence,
    EvidenceReviewAudit,
)
from app.models.workspace import (
    SavedInstitution,
    ApplicationQuestionPrompt,
    StudentQuestionResponse,
    StudentEssay,
    StudentRecommender,
    RecommenderInvitation,
    RecommendationSubmission,
    RecommendationStatusHistory,
    ApplicationRecommendation,
    StudentDocumentRecord,
    ApplicationDocumentLink,
)
from app.models.submission import (
    UniversitySubmissionIntegration,
    ApplicationSubmissionAttempt,
    ApplicationSubmissionReceipt,
)
from app.models.destination_verification import (
    InstitutionApplicationDestination,
    InstitutionDestinationAudit,
)

__all__ = [
    "Base",
    "User",
    "PathwayChangeLog",
    "UserPreference",
    "StudentProfile",
    "FirstYearProfile",
    "TransferProfile",
    "CitizenshipRecord",
    "StudentAward",
    "EducationalSystem",
    "GradingSystem",
    "EnrollmentRecord",
    "Course",
    "Country",
    "Institution",
    "AcademicProgram",
    "InstitutionCost",
    "IngestionRun",
    "DataProvenance",
    "DataQualityFlag",
    "RequirementSource",
    "RequirementTemplate",
    "InstitutionRequirement",
    "RequirementCondition",
    "Deadline",
    "InstitutionApplicationFee",
    "CountryQualification",
    "RequirementChangeAudit",
    "RequirementIssueReport",
    "CourseCatalog",
    "ArticulationAgreement",
    "CourseEquivalency",
    "MatchingPreference",
    "UniversityRecommendation",
    "StandardizedTest",
    "ExtracurricularActivity",
    "Application",
    "ApplicationRequirementStatus",
    "Document",
    "DocumentVersion",
    "DocumentScanResult",
    "DocumentUploadSession",
    "ApplicationVaultDocument",
    "DocumentExtraction",
    "DocumentTranslation",
    "CounselorConversation",
    "CounselorMessage",
    "ScholarshipProgram",
    "ScholarshipEligibilityRule",
    "GradeConversionRule",
    "CredentialRecognitionRule",
    "RagKnowledgeChunk",
    "ApplicationRoute",
    "ApplicationRouteAudit",
    "ApplicationStatusHistory",
    "ApplicationSubmissionEvidence",
    "EvidenceReviewAudit",
    "SavedInstitution",
    "ApplicationQuestionPrompt",
    "StudentQuestionResponse",
    "StudentEssay",
    "StudentRecommender",
    "RecommenderInvitation",
    "RecommendationSubmission",
    "RecommendationStatusHistory",
    "ApplicationRecommendation",
    "StudentDocumentRecord",
    "ApplicationDocumentLink",
    "UniversitySubmissionIntegration",
    "ApplicationSubmissionAttempt",
    "ApplicationSubmissionReceipt",
    "InstitutionApplicationDestination",
    "InstitutionDestinationAudit",
]
