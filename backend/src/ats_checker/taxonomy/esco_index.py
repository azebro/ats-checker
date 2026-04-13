from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dc_field

from rapidfuzz import fuzz
from rapidfuzz import process as rfprocess


@dataclass(frozen=True, slots=True)
class ESCOSkill:
    uri: str
    preferred_label: str
    alt_labels: list[str] = dc_field(default_factory=list)
    category: str = ""
    description: str = ""


# ---------------------------------------------------------------------------
# Bootstrap dataset — representative ESCO skills across key domains.
# Production will load from Azure AI Search.
# ---------------------------------------------------------------------------
_ESCO_SKILLS: list[dict[str, object]] = [
    # --- IT / Software ---
    {
        "uri": "http://data.europa.eu/esco/skill/python",
        "preferred_label": "Python",
        "alt_labels": ["Python programming", "Python 3"],
        "category": "IT",
        "description": "Use Python programming language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/javascript",
        "preferred_label": "JavaScript",
        "alt_labels": ["JS", "ECMAScript"],
        "category": "IT",
        "description": "Use JavaScript programming language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/typescript",
        "preferred_label": "TypeScript",
        "alt_labels": ["TS"],
        "category": "IT",
        "description": "Use TypeScript programming language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/java",
        "preferred_label": "Java",
        "alt_labels": ["Java programming", "Java SE"],
        "category": "IT",
        "description": "Use Java programming language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/csharp",
        "preferred_label": "C#",
        "alt_labels": ["C Sharp", "CSharp", ".NET C#"],
        "category": "IT",
        "description": "Use C# programming language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/cpp",
        "preferred_label": "C++",
        "alt_labels": ["CPP", "C plus plus"],
        "category": "IT",
        "description": "Use C++ programming language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/rust",
        "preferred_label": "Rust",
        "alt_labels": ["Rust programming"],
        "category": "IT",
        "description": "Use Rust programming language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/go",
        "preferred_label": "Go",
        "alt_labels": ["Golang", "Go programming"],
        "category": "IT",
        "description": "Use Go programming language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/sql",
        "preferred_label": "SQL",
        "alt_labels": ["Structured Query Language", "SQL querying"],
        "category": "IT",
        "description": "Use SQL for database management.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/html-css",
        "preferred_label": "HTML and CSS",
        "alt_labels": ["HTML", "CSS", "HTML5", "CSS3"],
        "category": "IT",
        "description": "Create and style web pages.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/react",
        "preferred_label": "React",
        "alt_labels": ["React.js", "ReactJS"],
        "category": "IT",
        "description": "Build user interfaces with React.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/angular",
        "preferred_label": "Angular",
        "alt_labels": ["Angular framework", "AngularJS"],
        "category": "IT",
        "description": "Build applications with Angular.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/vue",
        "preferred_label": "Vue.js",
        "alt_labels": ["Vue", "VueJS"],
        "category": "IT",
        "description": "Build user interfaces with Vue.js.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/nodejs",
        "preferred_label": "Node.js",
        "alt_labels": ["Node", "NodeJS"],
        "category": "IT",
        "description": "Server-side JavaScript runtime.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/docker",
        "preferred_label": "Docker",
        "alt_labels": ["Docker containers", "containerisation"],
        "category": "IT",
        "description": "Use Docker for containerisation.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/kubernetes",
        "preferred_label": "Kubernetes",
        "alt_labels": ["K8s", "container orchestration"],
        "category": "IT",
        "description": "Orchestrate containers with Kubernetes.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/aws",
        "preferred_label": "Amazon Web Services",
        "alt_labels": ["AWS", "AWS cloud"],
        "category": "IT",
        "description": "Use AWS cloud platform.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/azure",
        "preferred_label": "Microsoft Azure",
        "alt_labels": ["Azure", "Azure cloud"],
        "category": "IT",
        "description": "Use Microsoft Azure cloud platform.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/gcp",
        "preferred_label": "Google Cloud Platform",
        "alt_labels": ["GCP", "Google Cloud"],
        "category": "IT",
        "description": "Use Google Cloud Platform.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/git",
        "preferred_label": "Git",
        "alt_labels": ["Git version control", "GitHub", "GitLab"],
        "category": "IT",
        "description": "Use Git for version control.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/ci-cd",
        "preferred_label": "CI/CD",
        "alt_labels": [
            "continuous integration",
            "continuous delivery",
            "DevOps pipelines",
        ],
        "category": "IT",
        "description": "Implement CI/CD pipelines.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/agile",
        "preferred_label": "Agile methodology",
        "alt_labels": ["Agile", "Scrum", "Kanban", "Agile development"],
        "category": "IT",
        "description": "Apply Agile software development methods.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/rest-api",
        "preferred_label": "RESTful API design",
        "alt_labels": ["REST API", "RESTful services", "API development"],
        "category": "IT",
        "description": "Design and implement RESTful APIs.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/graphql",
        "preferred_label": "GraphQL",
        "alt_labels": ["GraphQL API"],
        "category": "IT",
        "description": "Build APIs with GraphQL.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/machine-learning",
        "preferred_label": "machine learning",
        "alt_labels": ["ML", "machine learning algorithms"],
        "category": "IT",
        "description": "Apply machine learning techniques.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/deep-learning",
        "preferred_label": "deep learning",
        "alt_labels": ["neural networks", "DL"],
        "category": "IT",
        "description": "Apply deep learning techniques.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/nlp",
        "preferred_label": "natural language processing",
        "alt_labels": ["NLP", "text analytics"],
        "category": "IT",
        "description": "Process and analyse natural language.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/data-analysis",
        "preferred_label": "data analysis",
        "alt_labels": ["data analytics", "statistical analysis"],
        "category": "IT",
        "description": "Analyse data to extract insights.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/data-visualisation",
        "preferred_label": "data visualisation",
        "alt_labels": ["data visualization", "dashboards", "reporting"],
        "category": "IT",
        "description": "Visualise data for stakeholders.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/cybersecurity",
        "preferred_label": "cybersecurity",
        "alt_labels": [
            "information security",
            "cyber security",
            "IT security",
        ],
        "category": "IT",
        "description": "Protect systems from cyber threats.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/cloud-computing",
        "preferred_label": "cloud computing",
        "alt_labels": ["cloud infrastructure", "cloud services"],
        "category": "IT",
        "description": "Manage cloud computing environments.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/databases",
        "preferred_label": "database management",
        "alt_labels": ["databases", "RDBMS", "database administration"],
        "category": "IT",
        "description": "Manage and administer databases.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/linux",
        "preferred_label": "Linux",
        "alt_labels": ["Linux administration", "Unix", "Linux OS"],
        "category": "IT",
        "description": "Administer Linux systems.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/terraform",
        "preferred_label": "Terraform",
        "alt_labels": [
            "infrastructure as code",
            "IaC",
            "HashiCorp Terraform",
        ],
        "category": "IT",
        "description": "Manage infrastructure as code with Terraform.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/microservices",
        "preferred_label": "microservices architecture",
        "alt_labels": ["microservices", "service-oriented architecture"],
        "category": "IT",
        "description": "Design microservices-based systems.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/testing",
        "preferred_label": "software testing",
        "alt_labels": [
            "test automation",
            "unit testing",
            "QA",
            "quality assurance",
        ],
        "category": "IT",
        "description": "Test software quality.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/mobile-dev",
        "preferred_label": "mobile application development",
        "alt_labels": [
            "mobile development",
            "iOS development",
            "Android development",
        ],
        "category": "IT",
        "description": "Develop mobile applications.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/ux-design",
        "preferred_label": "UX design",
        "alt_labels": ["user experience design", "UX", "user experience"],
        "category": "IT",
        "description": "Design user experiences.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/ui-design",
        "preferred_label": "UI design",
        "alt_labels": ["user interface design", "UI"],
        "category": "IT",
        "description": "Design user interfaces.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/power-bi",
        "preferred_label": "Power BI",
        "alt_labels": ["Microsoft Power BI", "PowerBI"],
        "category": "IT",
        "description": "Create reports and dashboards with Power BI.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/tableau",
        "preferred_label": "Tableau",
        "alt_labels": ["Tableau Desktop", "Tableau Server"],
        "category": "IT",
        "description": "Create visualisations with Tableau.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/mongodb",
        "preferred_label": "MongoDB",
        "alt_labels": ["Mongo", "NoSQL"],
        "category": "IT",
        "description": "Use MongoDB NoSQL database.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/postgresql",
        "preferred_label": "PostgreSQL",
        "alt_labels": ["Postgres"],
        "category": "IT",
        "description": "Use PostgreSQL relational database.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/redis",
        "preferred_label": "Redis",
        "alt_labels": ["Redis cache"],
        "category": "IT",
        "description": "Use Redis in-memory data store.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/elasticsearch",
        "preferred_label": "Elasticsearch",
        "alt_labels": ["Elastic", "ELK stack"],
        "category": "IT",
        "description": "Use Elasticsearch for search and analytics.",
    },
    # --- Business / Management ---
    {
        "uri": "http://data.europa.eu/esco/skill/project-management",
        "preferred_label": "project management",
        "alt_labels": ["PM", "project coordination"],
        "category": "Business",
        "description": "Manage projects to deliver outcomes.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/stakeholder-management",
        "preferred_label": "stakeholder management",
        "alt_labels": ["stakeholder engagement", "stakeholder relations"],
        "category": "Business",
        "description": "Manage relationships with stakeholders.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/strategic-planning",
        "preferred_label": "strategic planning",
        "alt_labels": ["strategy development", "business strategy"],
        "category": "Business",
        "description": "Develop strategic plans for organisations.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/budgeting",
        "preferred_label": "budgeting",
        "alt_labels": ["budget management", "financial planning"],
        "category": "Business",
        "description": "Plan and manage budgets.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/risk-management",
        "preferred_label": "risk management",
        "alt_labels": ["risk assessment", "risk analysis"],
        "category": "Business",
        "description": "Identify and mitigate risks.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/change-management",
        "preferred_label": "change management",
        "alt_labels": ["organisational change", "transformation management"],
        "category": "Business",
        "description": "Manage organisational change.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/business-analysis",
        "preferred_label": "business analysis",
        "alt_labels": [
            "BA",
            "requirements gathering",
            "business requirements",
        ],
        "category": "Business",
        "description": "Analyse business requirements.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/financial-accounting",
        "preferred_label": "financial accounting",
        "alt_labels": ["accounting", "bookkeeping", "financial reporting"],
        "category": "Business",
        "description": "Prepare and analyse financial accounts.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/marketing",
        "preferred_label": "marketing",
        "alt_labels": ["digital marketing", "marketing strategy"],
        "category": "Business",
        "description": "Plan and execute marketing activities.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/sales",
        "preferred_label": "sales",
        "alt_labels": ["selling", "business development", "B2B sales"],
        "category": "Business",
        "description": "Sell products or services.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/recruitment",
        "preferred_label": "recruitment",
        "alt_labels": ["talent acquisition", "hiring"],
        "category": "Business",
        "description": "Recruit and select candidates.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/procurement",
        "preferred_label": "procurement",
        "alt_labels": ["purchasing", "supply chain management"],
        "category": "Business",
        "description": "Manage procurement processes.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/negotiation",
        "preferred_label": "negotiation",
        "alt_labels": ["negotiate contracts", "deal negotiation"],
        "category": "Business",
        "description": "Negotiate agreements and contracts.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/leadership",
        "preferred_label": "leadership",
        "alt_labels": ["team leadership", "people management"],
        "category": "Business",
        "description": "Lead and motivate teams.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/communication",
        "preferred_label": "communication skills",
        "alt_labels": [
            "written communication",
            "verbal communication",
            "presentation skills",
        ],
        "category": "Business",
        "description": "Communicate effectively.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/problem-solving",
        "preferred_label": "problem solving",
        "alt_labels": ["analytical thinking", "critical thinking"],
        "category": "Business",
        "description": "Solve complex problems.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/time-management",
        "preferred_label": "time management",
        "alt_labels": ["prioritisation", "task management"],
        "category": "Business",
        "description": "Manage time effectively.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/teamwork",
        "preferred_label": "teamwork",
        "alt_labels": ["collaboration", "team working", "cooperative work"],
        "category": "Business",
        "description": "Work effectively in teams.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/customer-service",
        "preferred_label": "customer service",
        "alt_labels": ["client relations", "customer support"],
        "category": "Business",
        "description": "Provide customer service.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/supply-chain",
        "preferred_label": "supply chain management",
        "alt_labels": ["logistics", "supply chain"],
        "category": "Business",
        "description": "Manage supply chains and logistics.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/compliance",
        "preferred_label": "regulatory compliance",
        "alt_labels": ["compliance", "regulatory affairs"],
        "category": "Business",
        "description": "Ensure regulatory compliance.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/gdpr",
        "preferred_label": "GDPR compliance",
        "alt_labels": ["data protection", "privacy regulation"],
        "category": "Business",
        "description": "Ensure GDPR and data protection compliance.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/prince2",
        "preferred_label": "PRINCE2",
        "alt_labels": ["PRINCE2 methodology", "PRINCE2 practitioner"],
        "category": "Business",
        "description": "Apply PRINCE2 project management methodology.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/six-sigma",
        "preferred_label": "Six Sigma",
        "alt_labels": ["Lean Six Sigma", "process improvement"],
        "category": "Business",
        "description": "Apply Six Sigma quality methodology.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/crm",
        "preferred_label": "CRM systems",
        "alt_labels": [
            "customer relationship management",
            "Salesforce",
            "CRM software",
        ],
        "category": "Business",
        "description": "Use CRM systems for customer management.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/erp",
        "preferred_label": "ERP systems",
        "alt_labels": ["SAP", "enterprise resource planning", "Oracle ERP"],
        "category": "Business",
        "description": "Use ERP systems.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/excel",
        "preferred_label": "Microsoft Excel",
        "alt_labels": ["Excel", "spreadsheets", "advanced Excel"],
        "category": "Business",
        "description": "Use Microsoft Excel for analysis.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/presentation",
        "preferred_label": "presentation skills",
        "alt_labels": ["PowerPoint", "public speaking", "presenting"],
        "category": "Business",
        "description": "Deliver effective presentations.",
    },
    # --- Healthcare ---
    {
        "uri": "http://data.europa.eu/esco/skill/patient-care",
        "preferred_label": "patient care",
        "alt_labels": ["clinical care", "patient management"],
        "category": "Healthcare",
        "description": "Provide direct patient care.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/nursing",
        "preferred_label": "nursing",
        "alt_labels": ["registered nursing", "clinical nursing"],
        "category": "Healthcare",
        "description": "Provide professional nursing care.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/clinical-research",
        "preferred_label": "clinical research",
        "alt_labels": ["clinical trials", "medical research"],
        "category": "Healthcare",
        "description": "Conduct clinical research.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/pharmacology",
        "preferred_label": "pharmacology",
        "alt_labels": ["pharmaceuticals", "drug management"],
        "category": "Healthcare",
        "description": "Apply pharmacological knowledge.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/medical-imaging",
        "preferred_label": "medical imaging",
        "alt_labels": ["radiology", "diagnostic imaging", "X-ray"],
        "category": "Healthcare",
        "description": "Operate medical imaging equipment.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/physiotherapy",
        "preferred_label": "physiotherapy",
        "alt_labels": ["physical therapy", "rehabilitation"],
        "category": "Healthcare",
        "description": "Provide physiotherapy treatment.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/mental-health",
        "preferred_label": "mental health support",
        "alt_labels": ["counselling", "psychotherapy", "mental health care"],
        "category": "Healthcare",
        "description": "Provide mental health support.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/infection-control",
        "preferred_label": "infection control",
        "alt_labels": ["infection prevention", "hospital hygiene"],
        "category": "Healthcare",
        "description": "Manage infection prevention.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/first-aid",
        "preferred_label": "first aid",
        "alt_labels": ["emergency first aid", "BLS"],
        "category": "Healthcare",
        "description": "Administer first aid.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/health-safety",
        "preferred_label": "health and safety",
        "alt_labels": ["occupational health", "H&S", "workplace safety"],
        "category": "Healthcare",
        "description": "Manage health and safety standards.",
    },
    # --- Engineering ---
    {
        "uri": "http://data.europa.eu/esco/skill/cad",
        "preferred_label": "CAD design",
        "alt_labels": [
            "computer-aided design",
            "AutoCAD",
            "SolidWorks",
            "CAD",
        ],
        "category": "Engineering",
        "description": "Use CAD software for design.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/structural-analysis",
        "preferred_label": "structural analysis",
        "alt_labels": ["structural engineering", "FEA"],
        "category": "Engineering",
        "description": "Perform structural analysis.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/electrical-engineering",
        "preferred_label": "electrical engineering",
        "alt_labels": ["electronics", "circuit design"],
        "category": "Engineering",
        "description": "Apply electrical engineering principles.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/mechanical-engineering",
        "preferred_label": "mechanical engineering",
        "alt_labels": ["mechanics", "mechanical design"],
        "category": "Engineering",
        "description": "Apply mechanical engineering principles.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/quality-management",
        "preferred_label": "quality management",
        "alt_labels": ["ISO 9001", "quality control", "QMS"],
        "category": "Engineering",
        "description": "Manage quality standards.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/project-engineering",
        "preferred_label": "project engineering",
        "alt_labels": ["engineering project management"],
        "category": "Engineering",
        "description": "Manage engineering projects.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/plc-programming",
        "preferred_label": "PLC programming",
        "alt_labels": ["programmable logic controller", "industrial automation"],
        "category": "Engineering",
        "description": "Program PLCs for automation.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/bim",
        "preferred_label": "building information modelling",
        "alt_labels": ["BIM", "Revit"],
        "category": "Engineering",
        "description": "Use BIM for construction projects.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/environmental-engineering",
        "preferred_label": "environmental engineering",
        "alt_labels": ["environmental impact assessment", "sustainability"],
        "category": "Engineering",
        "description": "Apply environmental engineering.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/gis",
        "preferred_label": "GIS",
        "alt_labels": [
            "geographic information systems",
            "spatial analysis",
            "ArcGIS",
        ],
        "category": "Engineering",
        "description": "Use geographic information systems.",
    },
    # --- Education ---
    {
        "uri": "http://data.europa.eu/esco/skill/teaching",
        "preferred_label": "teaching",
        "alt_labels": ["instruction", "pedagogy", "lecturing"],
        "category": "Education",
        "description": "Teach and instruct learners.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/curriculum-development",
        "preferred_label": "curriculum development",
        "alt_labels": ["course design", "syllabus development"],
        "category": "Education",
        "description": "Develop educational curricula.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/assessment",
        "preferred_label": "assessment and evaluation",
        "alt_labels": ["student assessment", "grading", "evaluation"],
        "category": "Education",
        "description": "Assess and evaluate learner progress.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/elearning",
        "preferred_label": "e-learning",
        "alt_labels": ["online learning", "digital learning", "LMS"],
        "category": "Education",
        "description": "Develop and deliver e-learning content.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/special-needs",
        "preferred_label": "special educational needs",
        "alt_labels": ["SEN", "SEND", "inclusive education"],
        "category": "Education",
        "description": "Support learners with special educational needs.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/mentoring",
        "preferred_label": "mentoring",
        "alt_labels": ["coaching", "professional mentoring"],
        "category": "Education",
        "description": "Mentor and coach individuals.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/research",
        "preferred_label": "academic research",
        "alt_labels": ["research methodology", "scientific research"],
        "category": "Education",
        "description": "Conduct academic research.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/training-delivery",
        "preferred_label": "training delivery",
        "alt_labels": ["workshop facilitation", "corporate training"],
        "category": "Education",
        "description": "Deliver training programmes.",
    },
    # --- Cross-domain ---
    {
        "uri": "http://data.europa.eu/esco/skill/foreign-languages",
        "preferred_label": "foreign languages",
        "alt_labels": ["multilingual", "language proficiency"],
        "category": "Cross-domain",
        "description": "Use foreign languages professionally.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/technical-writing",
        "preferred_label": "technical writing",
        "alt_labels": ["documentation", "technical documentation"],
        "category": "Cross-domain",
        "description": "Write technical documents.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/report-writing",
        "preferred_label": "report writing",
        "alt_labels": ["business writing", "writing reports"],
        "category": "Cross-domain",
        "description": "Write professional reports.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/data-entry",
        "preferred_label": "data entry",
        "alt_labels": ["data input", "typing"],
        "category": "Cross-domain",
        "description": "Enter data accurately into systems.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/office-administration",
        "preferred_label": "office administration",
        "alt_labels": ["admin", "administration", "office management"],
        "category": "Cross-domain",
        "description": "Manage office operations.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/event-management",
        "preferred_label": "event management",
        "alt_labels": ["event planning", "event organisation"],
        "category": "Cross-domain",
        "description": "Plan and organise events.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/conflict-resolution",
        "preferred_label": "conflict resolution",
        "alt_labels": ["mediation", "dispute resolution"],
        "category": "Cross-domain",
        "description": "Resolve conflicts and disputes.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/adaptability",
        "preferred_label": "adaptability",
        "alt_labels": ["flexibility", "resilience"],
        "category": "Cross-domain",
        "description": "Adapt to changing circumstances.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/creativity",
        "preferred_label": "creativity",
        "alt_labels": ["creative thinking", "innovation"],
        "category": "Cross-domain",
        "description": "Apply creative thinking.",
    },
    {
        "uri": "http://data.europa.eu/esco/skill/decision-making",
        "preferred_label": "decision making",
        "alt_labels": ["judgement", "decision-making skills"],
        "category": "Cross-domain",
        "description": "Make effective decisions.",
    },
]


class ESCOIndex:
    """In-memory ESCO skills index with exact, synonym, and fuzzy search.

    Bootstrap dataset contains representative skills across IT, business,
    healthcare, engineering, and education domains. Production loads from
    Azure AI Search.
    """

    def __init__(self, skills: list[ESCOSkill] | None = None) -> None:
        self._skills: list[ESCOSkill] = []
        self._by_uri: dict[str, ESCOSkill] = {}
        self._by_label: dict[str, ESCOSkill] = {}
        self._by_alt: dict[str, ESCOSkill] = {}
        self._by_category: dict[str, list[ESCOSkill]] = {}
        self._all_labels: list[str] = []
        self._label_to_skill: dict[str, ESCOSkill] = {}
        self._load(skills)

    def _load(self, skills: list[ESCOSkill] | None) -> None:
        if skills is None:
            source = [
                ESCOSkill(
                    uri=str(entry["uri"]),
                    preferred_label=str(entry["preferred_label"]),
                    alt_labels=list(entry.get("alt_labels", [])),  # type: ignore[call-overload]
                    category=str(entry.get("category", "")),
                    description=str(entry.get("description", "")),
                )
                for entry in _ESCO_SKILLS
            ]
        else:
            source = skills
        for skill in source:
            self._skills.append(skill)
            self._by_uri[skill.uri] = skill
            key = skill.preferred_label.lower()
            self._by_label[key] = skill
            self._all_labels.append(key)
            self._label_to_skill[key] = skill
            for alt in skill.alt_labels:
                alt_key = alt.lower()
                self._by_alt[alt_key] = skill
                self._all_labels.append(alt_key)
                self._label_to_skill[alt_key] = skill
            cat = skill.category.lower()
            if cat not in self._by_category:
                self._by_category[cat] = []
            self._by_category[cat].append(skill)

    def search(self, query: str, limit: int = 5) -> list[ESCOSkill]:
        """Search skills by exact match, synonym match, then fuzzy match."""
        cleaned = query.strip().lower()
        if not cleaned:
            return []

        # Exact preferred-label match
        if cleaned in self._by_label:
            return [self._by_label[cleaned]]

        # Exact alt-label match
        if cleaned in self._by_alt:
            return [self._by_alt[cleaned]]

        # Fuzzy search across all labels
        matches = rfprocess.extract(
            cleaned,
            self._all_labels,
            scorer=fuzz.WRatio,
            limit=limit,
        )
        seen: set[str] = set()
        results: list[ESCOSkill] = []
        for label, score, _ in matches:
            if score < 50:
                continue
            skill = self._label_to_skill[label]
            if skill.uri not in seen:
                seen.add(skill.uri)
                results.append(skill)
        return results[:limit]

    def lookup_uri(self, uri: str) -> ESCOSkill | None:
        return self._by_uri.get(uri)

    def get_synonyms(self, skill_name: str) -> list[str]:
        """Return known alt labels for a skill."""
        key = skill_name.strip().lower()
        skill = self._by_label.get(key) or self._by_alt.get(key)
        if not skill:
            return []
        return list(skill.alt_labels)

    def get_related(self, uri: str) -> list[ESCOSkill]:
        """Return skills in the same category as the given URI."""
        skill = self._by_uri.get(uri)
        if not skill:
            return []
        cat = skill.category.lower()
        return [s for s in self._by_category.get(cat, []) if s.uri != uri]

    def get_by_label(self, key: str) -> ESCOSkill | None:
        """Public lookup by preferred label (case-insensitive)."""
        return self._by_label.get(key.lower())

    def get_by_alt(self, key: str) -> ESCOSkill | None:
        """Public lookup by alternative label (case-insensitive)."""
        return self._by_alt.get(key.lower())

    @property
    def skills(self) -> list[ESCOSkill]:
        return list(self._skills)
