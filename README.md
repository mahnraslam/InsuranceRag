# Insurance Policy RAG with RAGOps

A scalable Retrieval-Augmented Generation (RAG) system for querying insurance policy documents. The system uses document ingestion, vector-based retrieval and LLM-powered response generation to provide context-aware answers with source references.

## Project Overview

This project implements an insurance policy question-answering system covering policy information, coverage, exclusions and related queries.

### Key Features

- PDF-based insurance policy ingestion and processing.
- Text chunking and embedding generation.
- Vector storage and semantic search using **Qdrant**.
- Separate retrieval, generation and API gateway services.
- REST API built with **FastAPI**.
- LLM integration through the Groq API.
- Source-based citations in query responses.
- Document status tracking and retry handling.
- Containerized services using Docker Compose.
- Unit tests for core online pipeline components.
- Evaluation dataset and benchmarking preparation.

## System Architecture

The system consists of two main pipelines:

**1. Offline Ingestion Pipeline**

```text
Insurance Policy PDFs
        |
        v
Document Processing
        |
        v
Text Chunking
        |
        v
Embedding Generation
        |
        v
Qdrant Vector Database
```

**2. Online Query Pipeline**

```text
User Question
      |
      v
API Gateway
      |
      v
Retrieval Service
      |
      v
Query Embedding + Qdrant Search
      |
      v
Generation Service
      |
      v
LLM API (Groq)
      |
      v
Answer + Source Citations
```

## Technology Stack

| Component        | Technology             |
| ---------------- | ---------------------- |
| Backend API      | Python, FastAPI        |
| Vector Database  | Qdrant                 |
| Embeddings       | Open-source BGE model  |
| LLM Inference    | Groq API               |
| Database         | PostgreSQL             |
| Message Broker   | RabbitMQ               |
| Cache            | Redis                  |
| Containerization | Docker, Docker Compose |
| Testing          | Pytest, Ruff           |

## Project Structure

```text
InsuranceRag/
├── deploy/
│   └── compose/
├── libs/
│   └── ragcommon/
├── services/
│   ├── ingestion/
│   ├── embedding/
│   ├── retrieval/
│   ├── generation/
│   └── gateway/
├── tests/
│   └── unit/
├── data/
│   └── policies/
├── docker-compose.yml
├── .env.example
└── README.md
```

## Setup and Execution

### Prerequisites

- Docker Desktop
- Docker Compose
- Groq API key

### 1. Clone the repository

```bash
git clone https://github.com/mahnraslam/InsuranceRag.git
cd InsuranceRag
```

### 2. Configure environment variables

Create a `.env` file using the example:

```bash
copy .env.example .env
```

Configure the required API credentials and model settings in `.env`.

### 3. Start the services

```bash
docker compose up --build -d
```

### 4. Check running containers

```bash
docker compose ps
```

## API Usage

The online query endpoint is:

`POST /v1/query`

Example request:

```json
{
  "question": "Which events and circumstances are excluded from coverage under this policy?",
  "top_k": 5
}
```

Include the API key in the request header:

```text
X-API-Key: YOUR_API_KEY
```

Gateway URL (local):

`http://localhost:8000`

Health endpoint:

`http://localhost:8000/health`

## Testing

Run the unit tests using:

```bash
pytest tests/unit -v
```

Run code-quality checks using:

```bash
ruff check .
```

The project includes tests for the retrieval, generation, LLM client and gateway components.

## Evaluation and Scalability

The project includes evaluation-dataset preparation and infrastructure designed around independently deployable services.

Evaluation and performance work focuses on:

- Retrieval and answer quality.
- Faithfulness and answer relevancy.
- Context precision and recall.
- Response latency.
- Service scalability and reliability.
- Failure handling and graceful degradation.

## Repository

**GitHub:** [https://github.com/mahnraslam/InsuranceRag](https://github.com/mahnraslam/InsuranceRag)

**Project:** MLOps Assignment 03 — Building a Scalable RAG System with RAGOps

**Team:** Ayesha waheed and Mahnoor Aslam

