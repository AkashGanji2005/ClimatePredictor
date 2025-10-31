# ClimaRisk MVP

A comprehensive climate risk assessment platform that provides flood and heat risk predictions for any location in the Continental United States (CONUS). Built with Python, FastAPI, LightGBM, PostGIS, React, and Leaflet.

## 🌟 Features

- **Interactive Risk Assessment**: Click anywhere on the map to get instant climate risk predictions
- **Dual Hazard Analysis**: Separate flood and heat risk scoring with detailed explanations
- **Machine Learning Powered**: LightGBM models trained on weather patterns and geographic features
- **SHAP Explainability**: Feature importance explanations for model transparency
- **Batch Processing**: Upload CSV files for bulk risk assessment
- **Real-time Data Pipeline**: ETL system for ERA5-Land and NOAA GFS weather data
- **Modern UI**: Responsive React interface with interactive Leaflet maps

## 🏗️ Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   React UI      │    │   FastAPI API    │    │   PostgreSQL    │
│                 │◄──►│                  │◄──►│   + PostGIS     │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                │
                       ┌────────▼──────────┐
                       │     MinIO S3      │
                       │                   │
                       └───────────────────┘
                                ▲
                       ┌────────┴──────────┐
                       │   ETL Pipeline    │
                       │ (ERA5 + GFS Data) │
                       └───────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.10+ (for local development)
- Node.js 18+ (for local development)

### 1. Clone the Repository

```bash
git clone <repository-url>
cd Climate\ Predictor
```

### 2. Train the Models

First, generate the machine learning models:

```bash
cd Climate\ Predictor
python train_models.py
```

This will create trained LightGBM models and SHAP explainers in the `models/` directory.

### 3. Start the Services

```bash
# Start core services (database, storage, API, UI)
docker-compose up -d

# Wait for services to be healthy (about 30-60 seconds)
docker-compose ps

# Optional: Start ETL pipeline
docker-compose --profile etl up -d
```

### 4. Access the Application

- **Web UI**: http://localhost:3000
- **API Documentation**: http://localhost:8000/docs
- **MinIO Console**: http://localhost:9001 (admin/minioadmin)
- **Database**: localhost:5432 (climarisk/password)

## 📁 Project Structure

```
Climate Predictor/
├── api/                    # FastAPI backend
│   ├── main.py            # Main API application
│   ├── models/            # Pydantic schemas
│   ├── services/          # Business logic
│   ├── utils/             # Database & S3 utilities
│   └── requirements.txt   # Python dependencies
├── ui/                     # React frontend
│   ├── src/               # Source code
│   │   ├── components/    # React components
│   │   ├── services/      # API client
│   │   └── types.ts       # TypeScript interfaces
│   └── package.json       # Node dependencies
├── etl/                    # Data pipeline
│   ├── main.py            # ETL orchestrator
│   ├── weather_fetcher.py # Data fetching
│   ├── feature_generator.py # Feature engineering
│   └── s3_uploader.py     # Data storage
├── models/                 # Trained ML models
├── data/                   # Raw data storage
├── docker-compose.yml      # Container orchestration
├── init-db.sql            # Database schema
├── train_models.py        # Model training script
└── README.md              # This file
```

## 🔧 Development

### Local API Development

```bash
cd api
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### Local UI Development

```bash
cd ui
npm install
npm start
```

### Running ETL Pipeline

```bash
cd etl
pip install -r requirements.txt

# Run daily pipeline once
python main.py daily

# Run historical backfill
python main.py backfill 2023-01-01 2023-12-31

# Start scheduled pipeline
python main.py schedule
```

### Model Training

```bash
# Train new models with updated data
python train_models.py
```

## 📊 API Endpoints

### Core Endpoints

- `GET /health` - Health check
- `POST /risk` - Single location risk assessment
- `POST /risk/batch` - Batch risk assessment

### Risk Assessment Request

```json
{
  "lat": 40.7128,
  "lon": -74.0060
}
```

### Risk Assessment Response

```json
{
  "score": 0.65,
  "hazards": {
    "flood": 0.72,
    "heat": 0.58
  },
  "explain": {
    "flood": [
      {
        "feature": "precip_7day_max",
        "importance": 0.145,
        "value": 45.2
      }
    ],
    "heat": [
      {
        "feature": "temp_max_7day",
        "importance": 0.231,
        "value": 38.5
      }
    ]
  }
}
```

## 🛠️ Configuration

### Environment Variables

#### API Service
- `DATABASE_URL`: PostgreSQL connection string
- `S3_ENDPOINT_URL`: S3/MinIO endpoint
- `AWS_ACCESS_KEY_ID`: S3 access key
- `AWS_SECRET_ACCESS_KEY`: S3 secret key
- `S3_BUCKET`: S3 bucket name

#### ETL Service
- `CDS_API_KEY`: Copernicus Climate Data Store API key
- `CDS_API_URL`: CDS API endpoint

#### UI Service
- `REACT_APP_API_URL`: Backend API URL

## 🌍 Data Sources

### Weather Data
- **ERA5-Land**: Historical reanalysis data from Copernicus Climate Data Store
- **NOAA GFS**: 7-day weather forecasts from NOAA

### Geographic Data
- **Elevation**: Digital Elevation Models (DEM)
- **Land Cover**: National Land Cover Database (NLCD)
- **Impervious Surface**: USGS impervious surface data

## 🤖 Machine Learning Models

### Features Used
- **Weather**: Precipitation patterns, temperature anomalies, pressure, humidity
- **Geographic**: Elevation, slope, distance to coast, land cover percentages
- **Temporal**: Seasonal patterns, historical trends

### Model Performance
- **Flood Model**: AUC ~0.85, trained on precipitation and drainage patterns
- **Heat Model**: AUC ~0.82, trained on temperature and urban heat island effects

### Explainability
- SHAP (SHapley Additive exPlanations) for feature importance
- Top contributing factors displayed for each prediction
- Model transparency for decision support

## 📈 Usage Examples

### Interactive Web Interface
1. Visit http://localhost:3000
2. Click anywhere on the map for instant risk assessment
3. Use the search bar for specific coordinates
4. View detailed explanations and hazard breakdowns

### Batch Processing
1. Prepare CSV file with `lat,lon` columns
2. Use the batch upload interface
3. Download results with risk scores and explanations

### API Integration
```python
import requests

# Single location assessment
response = requests.post('http://localhost:8000/risk', 
                        json={'lat': 40.7128, 'lon': -74.0060})
risk_data = response.json()
print(f"Overall Risk: {risk_data['score']:.1%}")
```

## 🔒 Security Considerations

- API rate limiting (production deployment)
- Input validation and sanitization
- Secure S3 credentials management
- Database connection encryption
- CORS configuration for web security

## 🚀 Production Deployment

### Docker Production Build
```bash
# Build production images
docker-compose -f docker-compose.prod.yml build

# Deploy with production configuration
docker-compose -f docker-compose.prod.yml up -d
```

### Environment Setup
1. Configure production database (AWS RDS, Google Cloud SQL)
2. Set up S3 bucket for data storage
3. Configure CI/CD pipeline
4. Set up monitoring and logging
5. Configure domain and SSL certificates

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Troubleshooting

### Common Issues

1. **Models not found**: Run `python train_models.py` to generate models
2. **Database connection failed**: Ensure PostgreSQL is running and accessible
3. **API health check failing**: Check if all dependencies are installed
4. **React build errors**: Run `npm install` in the ui directory
5. **ETL pipeline errors**: Verify S3 credentials and connectivity

### Debug Commands

```bash
# Check service health
docker-compose ps
docker-compose logs api
docker-compose logs ui

# Reset database
docker-compose down -v
docker-compose up -d postgres

# Rebuild specific service
docker-compose build api
docker-compose up -d api
```

### Log Locations
- API logs: `docker-compose logs api`
- UI logs: `docker-compose logs ui`
- ETL logs: `etl/etl.log`
- Database logs: `docker-compose logs postgres`

## 📞 Support

For issues and questions:
1. Check the troubleshooting section above
2. Review API documentation at http://localhost:8000/docs
3. Check existing GitHub issues
4. Create a new issue with detailed information

---

**ClimaRisk MVP** - Empowering climate-informed decision making through advanced risk assessment technology. 
