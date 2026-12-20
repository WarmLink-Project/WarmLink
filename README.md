# WarmLink

**A complete winter-relief coordination platform.**

🌐 **Live website:** https://warmlink.amplify.app/

Built by **Team Brute Force** for **AWS Winter Hacks, December 2026**.

![WarmLink Architecture Overview](docs/WarmLink_Architecture_Overview.png)

## About the Project

WarmLink is a winter-relief coordination platform designed to help people in need receive essential supplies such as blankets, winter clothing and food. It brings requesters, donors, NGO coordinators and volunteers together on a single platform.

The platform streamlines the process from submitting and verifying requests to managing available resources, allocating donations and tracking deliveries. Its main goal is to make winter-relief operations more organised, transparent and efficient.

## Key Features

1. **Request Management** – Users can submit requests by describing their requirements and uploading supporting photos. They can also provide location details and track the status of their requests.
2. **Resource Allocation** – WarmLink uses Greedy, MILP and Hybrid allocation approaches to distribute available resources. Requests are prioritised based on factors such as urgency, vulnerable beneficiaries, number of beneficiaries, waiting time and logistical considerations.
3. **Role-Based Dashboards** – Separate dashboards for requesters, donors, NGO coordinators and volunteers, with functionality based on their respective roles.
4. **Donation and Inventory Management** – Donations and available stock can be managed centrally. NGO coordinators can monitor inventory and review resource availability before approving allocations.
5. **Delivery Management** – Volunteers can be assigned deliveries and update their progress through different delivery stages. The platform also supports photographic proof of delivery.
6. **Maps and Analytics** – Interactive maps display request and delivery locations, while analytics provide an overview of requests, donations, inventory and delivery activity.

## Workflow

Submit Request → AI Assistance (extract info) → NGO Verification → Allocation (Greedy / MILP / Hybrid) → Assign Delivery to Volunteer → Confirm Delivery

## Tech Stack

| Area | Technologies |
| --- | --- |
| Frontend | React.js, Vite, JavaScript, Tailwind CSS, React Router, Lucide React, Axios |
| Backend | Python 3.12, REST APIs, JWT authentication (PyJWT), boto3, jsonschema |
| Database and Storage | Amazon DynamoDB, Amazon S3 |
| Allocation and Optimisation | Greedy algorithm, Mixed Integer Linear Programming (MILP), Hybrid allocation, SciPy |
| AWS and Deployment | AWS Lambda, Amazon API Gateway, AWS IAM, AWS SAM, AWS CloudFormation, AWS Systems Manager Parameter Store, Amazon CloudWatch, AWS Amplify, AWS CLI |
| Maps and Visualisation | React Leaflet, OpenStreetMap, Recharts |
| Version Control and Testing | Git, GitHub, pytest, moto, Python-based end-to-end API testing |

## AWS Cloud Architecture

WarmLink uses AWS to provide a serverless cloud infrastructure for its frontend, backend processing, data storage and application operations.

Our frontend is built using React and Vite and hosted on **AWS Amplify**, which makes the application accessible through a web interface.

For backend operations, we use **Amazon API Gateway** as the entry point for REST API requests. It routes incoming requests to four separate **AWS Lambda** functions, developed using Python 3.12. These functions are divided into Core, AI, Allocation and Operations, with each handling a different part of the application.

For data management, we use **Amazon DynamoDB**, which contains eight tables to store information related to users, requests, donations, inventory, allocations, deliveries and other application records.

We use **Amazon S3** with a private bucket for supporting photographs and delivery-proof images. File access is designed to work through temporary presigned URLs.

For AI-assisted request processing and allocation explanations, we have integrated our application code with **Amazon Bedrock**. The integration is present, although live model inference has not been verified.

We also use **AWS Systems Manager Parameter Store** to manage application configuration and sensitive values, while **Amazon CloudWatch Logs** helps us inspect backend execution logs and troubleshoot errors.

**AWS IAM** provides the roles and permissions required by our Lambda functions. We use **AWS SAM** and **AWS CloudFormation** to define and deploy the serverless infrastructure.

Overall, AWS brings together our frontend hosting, backend execution, database, file storage and application infrastructure, allowing WarmLink to manage relief requests, donations, resource allocation and deliveries through a centralised platform.

## Objective

The objective of WarmLink is to improve the coordination of winter-relief activities through a centralised cloud-based platform. By combining resource management, allocation algorithms, interactive maps and delivery tracking, it aims to help NGOs and volunteers manage relief operations more effectively and ensure that available resources reach the people who need them.

## Team Brute Force

| Member | Contribution |
| --- | --- |
| **Aman Verma** ([@amnv593-netizen](https://github.com/amnv593-netizen)) | Led frontend development, building the user interface, dashboards and overall user experience. |
| **Dhruv Tayal** ([@Dhruvtayal30](https://github.com/Dhruvtayal30)) | Worked on the AI integration and resource allocation engine, including the optimisation approaches used to distribute resources. |
| **Sudipta Sarkar** ([@sudipta0008](https://github.com/sudipta0008)) | Handled backend development, AWS integration, serverless functions and database connectivity. |
| **Daksh Gudwani** ([@DakshGud](https://github.com/DakshGud)) | Worked on interactive maps, delivery management, analytics, and end-to-end integration and testing. |

## Documentation

- [Architecture and integration specification](docs/architecture.md)
- [API reference](docs/api.md)
- [Deployment guide](docs/deployment.md)
- [Integration notes](docs/integration.md)
- [Frontend README](frontend/README.md)

*Created for AWS Winter Hacks, December 2026.*
