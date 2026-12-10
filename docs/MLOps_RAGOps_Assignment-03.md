Machine Learning Operations (MLOps) 

**Assignment 03: Building a Scalable RAG System with  RAGOps** 

**1\. Objective** 

Design, develop, deploy and evaluate a scalable Retrieval-Augmented Generation (RAG) system. Go beyond a  functional chatbot and address the engineering and operational challenges of production AI: independent  scaling, containerized deployment, monitoring, centralized logging, performance benchmarking and  automated quality evaluation. 

**2\. Technology requirements** 

| Component  | Technology |
| :---- | :---- |
| Vector database  | Qdrant |
| Embedding model  | Any open-source model |
| LLM inference  | Any LLM API (e.g., OpenAI, Gemini or Groq) |
| REST API  | FastAPI or equivalent |
| Containerization / orchestration  | Docker / Docker Compose |
| Monitoring  | Prometheus and Grafana |
| Centralized logging  | Grafana Loki or equivalent |
| Load testing  | Locust or k6 |
| RAG evaluation  | Ragas or equivalent |
| Caching  | Redis (optional) |

**3\. System architecture** 

Design two independently deployable pipelines sharing a Qdrant vector database. Use the same embedding  model and compatible preprocessing for indexing and querying.

| Offline pipeline — ingestion  | Online pipeline — query processing |
| :---- | :---- |
| Source documents → parsing and chunking  | User query → API gateway |
| Document embedding service  | Query embedding service |
| Index vectors and metadata → Qdrant  | Qdrant retrieval → prompt construction |
| Incremental indexing and error handling  | LLM API → answer with source citations |

Machine Learning Operations (MLOps) 

**3.1 Offline pipeline**  

• Load and parse documents; clean and preprocess text. 

• Split documents into chunks and generate embeddings using an open-source model. • Store vectors and relevant metadata (document ID, page and section) in Qdrant. 

• Index new documents without interrupting the online pipeline. 

• Prevent duplicate indexing; handle and log ingestion failures. 

**3.2 Online pipeline: query processing** 

• Receive queries through a REST API and convert them into embeddings. 

• Retrieve relevant chunks from Qdrant and construct prompts using retrieved context. • Generate responses using an LLM API and return references to source documents. • Abstain when sufficient information is unavailable. 

• Record query processing time, errors and retrieval statistics. 

**4\. Dataset requirements** 

Develop an Insurance Policy Question-Answering System covering policy coverage, exclusions, eligibility and  claim procedures. All groups should use the same instructor-approved dataset snapshot for fair comparison. 

| Candidate dataset  | Description |
| :---- | :---- |
| UBL Insurers — Policy Wordings  | Real insurance policy PDFs. Candidate URL:   https\://ublinsurers.com/media/policy-wordings |

**4.1 Sample evaluation queries** 

| Question |
| :---- |
| What risks are covered under the motor insurance policy? |
| What are the major exclusions under the home insurance policy? |
| Does international travel insurance cover medical emergencies? |
| What documents are required to submit a motor insurance claim? |
| Does motor insurance cover damage caused by flooding? |
| What is the difference between domestic and international travel insurance coverage? |
| Under what circumstances can an insurance claim be rejected? |
| Does home insurance cover theft? What conditions apply? |
| Does travel insurance cover damage to a spacecraft? |
| What is the price of Bitcoin today? |

**5\. Containerization and scalability** 

Each major component must be independently containerized, deployable and scalable.

| Service  | Scaling strategy |
| :---- | :---- |
| Ingestion  | Multiple workers |

Machine Learning Operations (MLOps) 

| Service  | Scaling strategy |
| :---- | :---- |
| Embedding  | Multiple replicas |
| Qdrant  | Sharding and replication |
| Retrieval  | Multiple replicas |
| Generation  | Multiple replicas |
| API gateway  | Load balancing and replicas |
| Monitoring stack  | Independent deployment |
| Evaluation  | Parallel workers |

**5.1 Required demonstrations** 

• Independent horizontal scaling of stateless services and load balancing across replicas. • Persistent Qdrant storage and distributed deployment using sharding and replication. • Communication between services through REST APIs or message queues. 

• Separation of offline and online workloads; online availability during ingestion. 

• Health checks, timeouts, bounded retries and graceful failure handling. 

• Secure API key management using environment variables or secrets. 

• Deploy the complete system using Docker Compose; Kubernetes is optional. 

**6\. Monitoring and centralized logging** 

Use Prometheus for metrics, Grafana for dashboards and Loki for centralized logs. All ingestion, embedding,  retrieval and generation services must be instrumented. Distributed tracing with OpenTelemetry and Tempo is  optional. 

| Metric  | Description |
| :---- | :---- |
| Request throughput  | Requests processed per second |
| End-to-end latency  | Total query processing time |
| P50, P95, P99 latency  | Response latency distribution |
| Embedding / retrieval / LLM latency  | Processing time for each stage |
| Error rate  | Percentage of failed requests |
| CPU and memory  | Resource utilization per service |
| Token consumption  | Input and output tokens |
| Ingestion throughput  | Documents or chunks indexed per second |
| Qdrant statistics  | Vector count, query latency and storage utilization |
| LLM API cost  | Estimated generation cost |

**6.1 Logging and alerts** 

Generate structured logs with timestamps, service names, unique request IDs, processing times, errors,  retrieved document IDs and LLM API failures. Do not log credentials or sensitive information. Configure at least  three alerts for high latency, high error rates and service unavailability.  
Machine Learning Operations (MLOps) 

**7\. RAG evaluation** 

Implement an automated evaluation pipeline using Ragas or an equivalent framework. Measure latency  through application instrumentation. 

| Metric  | Description |
| :---- | :---- |
| Answer Relevancy  | Relevance of the generated answer to the question |
| Faithfulness  | Support for generated claims in retrieved context |
| Context Precision  | Whether relevant chunks rank above irrelevant chunks |
| Context Recall  | Whether sufficient reference evidence was retrieved |
| Answer Correctness  | Accuracy against the reference answer |
| Latency  | Time to generate a response |

**7.1 Evaluation dataset** 

Prepare at least 50 common evaluation questions with manually verified reference answers and source  references. Evaluate correct abstention separately for unanswerable and irrelevant questions. 

| Question category  | Minimum |
| :---- | :---- |
| Simple factual  | 15 |
| Complex and conditional  | 10 |
| Cross-document reasoning  | 10 |
| Exclusions and limitations  | 5 |
| Unanswerable  | 5 |
| Irrelevant  | 5 |
| Total  | 50 |

**7.2 Experimental evaluation** 

Investigate at least three parameters: chunk size (256, 512, 1,024 tokens), overlap (0%, 10%, 20%), top-k (3, 5,  10), embedding models, LLMs, or retrieval with and without reranking. Discuss trade-offs in quality, latency,  resource consumption and cost. 

| Config.  | Faithfulness  | Relevancy  | Precision  | Recall  | Avg. latency |
| :---- | :---- | :---- | :---- | :---- | :---- |
| A  | 0.82  | 0.85  | 0.76  | 0.81  | 1.8 s |
| B  | 0.89  | 0.90  | 0.84  | 0.88  | 2.4 s |
| C  | 0.91  | 0.92  | 0.87  | 0.93  | 3.1 s |

Illustrative results only. Report actual measured results, including answer correctness.  
Machine Learning Operations (MLOps) 

**8\. Load testing and scalability evaluation** 

Use Locust, k6 or equivalent to compare 1, 2 and 4 service replicas under the following workloads. 

| Scenario  | Concurrent users |
| :---- | :---- |
| Baseline  | 1 |
| Light  | 10 |
| Moderate  | 25 |
| High  | 50 |
| Peak  | 100 |

Report throughput, average and P95 latency, error rate, CPU and memory utilization, bottlenecks and  improvements from horizontal scaling. Produce comparative graphs using actual measurements. Document  external LLM rate limits. A simulated LLM endpoint may be used for infrastructure testing, but report these  results separately from real end-to-end RAG performance. 

**9\. Reliability and fault-tolerance testing** 

| Failure scenario  | Expected behavior |
| :---- | :---- |
| Embedding replica fails  | Route requests to available replicas |
| Qdrant node fails  | Continue retrieval where replication and consistency permit |
| LLM API unavailable  | Bounded retries and graceful error response |
| Invalid document uploaded  | Log failure without crashing ingestion |
| Duplicate document uploaded  | Prevent duplicate indexing |
| High concurrent load  | Load balancing or controlled backpressure |
| Relevant context unavailable  | Abstain rather than generate unsupported answers |

**10\. Submission requirements** 

• GitHub repository with complete source code, architecture diagram, Dockerfiles and Docker Compose  configuration. 

• README with installation and deployment instructions, API documentation, dataset and evaluation  questions with reference answers. 

• Grafana dashboards, monitoring and centralized logging URL (**Live URL**). 

• Load testing scripts and results; automated RAG evaluation scripts and results. 

• Technical report discussing architecture, experiments, bottlenecks, limitations and improvements; live  demonstration. 

After documented prerequisite configuration, deploy using: docker compose up \--build \-d  
Machine Learning Operations (MLOps) 

**11\. Bonus features** 

• Redis-based embedding, retrieval or semantic caching. 

• Hybrid dense and sparse vector search; reranking. 

• Asynchronous ingestion using RabbitMQ or Kafka. 

• Kubernetes deployment with horizontal pod autoscaling. 

• Distributed tracing using OpenTelemetry and Grafana Tempo. 

• CI/CD with automated RAG evaluation and quality regression detection. 

• Document versioning and incremental indexing. 

**12\. Expected learning outcomes** 

Students should be able to design production-oriented RAG systems, independently scale distributed AI  services, monitor and troubleshoot applications, systematically evaluate retrieval and generation quality, and  understand engineering trade-offs in deploying AI systems at scale. 

Important: The primary focus is not an attractive chatbot interface. Students will be evaluated on engineering  decisions and experimentally demonstrated reliability, scalability, observability and quality.