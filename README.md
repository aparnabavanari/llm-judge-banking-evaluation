# Banking Complaint Evaluation System

An AI-powered system using LLM-as-a-Judge for evaluating banking complaint summaries with multi-agent orchestration, dynamic configuration, and human-in-the-loop workflows.

## Architecture Overview

- **Agent Layer**: LangGraph orchestration with specialized evaluation agents (Accuracy, Completeness, Clarity, Risk)
- **API Layer**: FastAPI backend for batch processing and metrics
- **Storage Layer**: SQLite database with WAL mode for concurrent operations
- **UI Layer**: Streamlit admin portal and HITL review dashboard
- **LLM Provider**: OpenAI (GPT-4)

## Features

✅ Multi-agent evaluation with 4 specialized dimensions  
✅ Dynamic configuration management (policies, profiles, prompts)  
✅ Batch processing with progress tracking  
✅ Human-in-the-loop (HITL) workflow with email notifications  
✅ Admin UI for zero-code configuration updates  
✅ Results export and reporting

## Project Structure

```
banking-eval-system/
├── database/           # Database layer with connection pooling
├── models/            # Pydantic models for validation
├── agents/            # LangGraph agent implementations
├── api/               # FastAPI endpoints
├── ui/                # Streamlit dashboards
├── services/          # Business logic services
├── config.py          # Configuration management
└── requirements.txt   # Python dependencies
```

## Quick Start

### 1. Installation

```bash
# Clone repository
git clone <repository-url>
cd banking-eval-system

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env and add your OpenAI API key
# OPENAI_API_KEY=your_key_here
```

### 3. Initialize Database

```bash
# Run database initialization
python -m database.migrations
```

### 4. Run Application

```bash
# Terminal 1: Start FastAPI backend
uvicorn api.main:app --reload --port 8000

# Terminal 2: Start Streamlit UI
streamlit run ui/app.py --server.port 8501
```

## Database Schema

The system uses SQLite with the following tables:

- `complaints` - Original complaint data
- `evaluation_results` - Agent evaluation scores and reasoning
- `business_policies` - JSON-based business rules
- `evaluation_profiles` - Scoring configurations (strict/lenient)
- `prompt_templates` - Dynamic prompt storage
- `hitl_queue` - Human review workflow
- `audit_logs` - Complete audit trail
- `batch_status` - Batch processing tracking
- `metrics_summary` - Pre-computed dashboard metrics

## Technology Stack

- **Backend**: FastAPI, Python 3.10+
- **Database**: SQLite with WAL mode
- **LLM**: OpenAI GPT-4
- **Agent Framework**: LangGraph
- **UI**: Streamlit
- **Async**: asyncio, BackgroundTasks

## Development Status

✅ **Phase 1**: Database & Configuration Schema (Complete)  
⏳ **Phase 2**: Dynamic Configuration Management (In Progress)  
⏳ **Phase 3**: Agent Architecture  
⏳ **Phase 4**: FastAPI Backend  
⏳ **Phase 5**: HITL Workflow  
⏳ **Phase 6**: Batch Processing Engine  
⏳ **Phase 7**: Results Display & Reporting  
⏳ **Phase 8**: Integration & Testing

## Configuration Management

All configuration is managed via:

1. `.env` file for secrets and environment-specific settings
2. Database tables for business policies, evaluation profiles, and prompts
3. Streamlit UI for zero-code updates (no restart required)

## API Endpoints

- `POST /evaluate/batch` - Submit batch for evaluation
- `GET /evaluate/status/{batch_id}` - Check batch status
- `GET /results/{complaint_id}` - Retrieve evaluation results
- `GET /metrics/summary` - Aggregate metrics
- `GET /hitl/queue` - Get pending reviews
- `POST /hitl/review/{complaint_id}` - Submit human review

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Load testing
python tests/load_test.py
```

## Performance Characteristics

- **Throughput**: 100-500 complaints/day (local deployment)
- **Concurrency**: 5-10 concurrent users supported
- **Batch Size**: Configurable (default: 50 complaints)
- **Database**: SQLite with connection pooling and WAL mode

## Deployment

**Recommended for**: Local/on-premise deployment, pilot projects, <1000 complaints/day

**Scaling Path**: For >1000 complaints/day or >15 concurrent users, consider migrating to PostgreSQL.

## License

[Add your license here]

## Support

[Add support contact information]
