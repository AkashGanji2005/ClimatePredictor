import React from 'react';
import { RiskData } from '../types';
import { formatRiskScore, getRiskColor, getRiskLevel } from '../services/api';

interface RiskDisplayProps {
  riskData: RiskData;
}

const RiskDisplay: React.FC<RiskDisplayProps> = ({ riskData }) => {
  const { score, hazards, explain } = riskData;

  const renderHazardBar = (hazardScore: number, label: string, color: string) => (
    <div className="hazard-bar-container">
      <div className="hazard-label">
        <span>{label}</span>
        <span className="hazard-score">{formatRiskScore(hazardScore)}</span>
      </div>
      <div className="hazard-bar">
        <div
          className="hazard-fill"
          style={{
            width: `${hazardScore * 100}%`,
            backgroundColor: color,
          }}
        />
      </div>
    </div>
  );

  const renderExplanations = (explanations: typeof explain.flood, title: string) => (
    <div className="explanations-section">
      <h4>{title} Risk Factors</h4>
      <div className="explanations-list">
        {explanations.slice(0, 8).map((item, index) => (
          <div key={index} className="explanation-item">
            <div className="explanation-header">
              <span className="feature-name">{item.feature.replace(/_/g, ' ')}</span>
              <span className={`importance ${item.importance > 0 ? 'positive' : 'negative'}`}>
                {item.importance > 0 ? '+' : ''}{item.importance.toFixed(3)}
              </span>
            </div>
            <div className="explanation-details">
              <span className="feature-value">Value: {item.value.toFixed(2)}</span>
              <div className="importance-bar">
                <div
                  className="importance-fill"
                  style={{
                    width: `${Math.abs(item.importance) * 100}%`,
                    backgroundColor: item.importance > 0 ? '#dc3545' : '#28a745',
                  }}
                />
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );

  return (
    <div className="risk-display">
      <div className="overall-risk-section">
        <h3>Overall Climate Risk</h3>
        <div className="risk-score-display">
          <div
            className="risk-score-circle"
            style={{ backgroundColor: getRiskColor(score) }}
          >
            <span className="risk-percentage">{formatRiskScore(score)}</span>
            <span className="risk-level">{getRiskLevel(score)}</span>
          </div>
        </div>
        <p className="risk-description">
          This location has a <strong>{getRiskLevel(score).toLowerCase()}</strong> overall climate risk 
          based on flood and heat hazard assessment.
        </p>
      </div>

      <div className="hazards-section">
        <h3>Hazard Breakdown</h3>
        <div className="hazard-bars">
          {renderHazardBar(hazards.flood, '🌊 Flood Risk', '#007bff')}
          {renderHazardBar(hazards.heat, '🔥 Heat Risk', '#fd7e14')}
        </div>
      </div>

      <div className="explanations-container">
        {renderExplanations(explain.flood, 'Flood')}
        {renderExplanations(explain.heat, 'Heat')}
      </div>

      <div className="risk-methodology">
        <h4>About These Scores</h4>
        <div className="methodology-content">
          <p>
            <strong>Risk scores</strong> range from 0% (no risk) to 100% (extreme risk) and are 
            calculated using machine learning models trained on historical weather data, 
            geographic features, and climate patterns.
          </p>
          <ul>
            <li><strong>Flood Risk:</strong> Based on precipitation patterns, land cover, elevation, and drainage characteristics</li>
            <li><strong>Heat Risk:</strong> Based on temperature patterns, urban heat island effects, and geographic factors</li>
          </ul>
          <p>
            <strong>Feature importance</strong> values show how much each factor contributes to 
            increasing (+) or decreasing (-) the risk score. Larger absolute values indicate 
            more influential factors.
          </p>
        </div>
      </div>
    </div>
  );
};

export default RiskDisplay; 