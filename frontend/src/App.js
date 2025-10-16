import { useState } from "react";
import "@/App.css";
import { Upload, Leaf, Activity, Package, Sprout, ChevronDown, ChevronUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { toast } from "sonner";
import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState(null);
  const [showCultivationGuide, setShowCultivationGuide] = useState(false);

  const handleFileSelect = (event) => {
    const file = event.target.files[0];
    if (file) {
      if (!file.type.startsWith('image/')) {
        toast.error('Please select a valid image file');
        return;
      }
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
      setAnalysis(null);
    }
  };

  const handleDrop = (event) => {
    event.preventDefault();
    const file = event.dataTransfer.files[0];
    if (file && file.type.startsWith('image/')) {
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
      setAnalysis(null);
    } else {
      toast.error('Please drop a valid image file');
    }
  };

  const handleDragOver = (event) => {
    event.preventDefault();
  };

  const analyzeImage = async () => {
    if (!selectedFile) {
      toast.error('Please select an image first');
      return;
    }

    setAnalyzing(true);
    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      const response = await axios.post(`${API}/analyze-crop`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      setAnalysis(response.data);
      toast.success('Analysis complete!');
    } catch (error) {
      console.error('Analysis error:', error);
      toast.error('Failed to analyze image. Please try again.');
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div className="App">
      {/* Hero Section */}
      <section className="hero-section">
        <div className="hero-overlay"></div>
        <div className="hero-content">
          <div className="hero-icon">
            <Leaf size={56} />
          </div>
          <h1 data-testid="hero-title">AgroVision AI</h1>
          <p data-testid="hero-subtitle">Smart Agriculture Assistant</p>
          <p className="hero-description">
            Snap a photo, detect diseases, get expert recommendations
          </p>
        </div>
      </section>

      {/* Main Content */}
      <div className="main-container">
        {/* Upload Section */}
        <Card className="upload-card" data-testid="upload-card">
          <CardHeader>
            <CardTitle className="upload-title">
              <Upload size={24} />
              Upload Crop Image
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div
              className="dropzone"
              onDrop={handleDrop}
              onDragOver={handleDragOver}
              data-testid="dropzone"
            >
              {previewUrl ? (
                <div className="preview-container">
                  <img src={previewUrl} alt="Preview" className="preview-image" data-testid="preview-image" />
                </div>
              ) : (
                <div className="dropzone-content">
                  <Leaf size={48} className="dropzone-icon" />
                  <p>Drag & drop your crop image here</p>
                  <p className="dropzone-subtext">or click to browse</p>
                </div>
              )}
              <input
                type="file"
                accept="image/*"
                onChange={handleFileSelect}
                className="file-input"
                data-testid="file-input"
              />
            </div>

            <Button
              onClick={analyzeImage}
              disabled={!selectedFile || analyzing}
              className="analyze-button"
              data-testid="analyze-button"
            >
              {analyzing ? (
                <>
                  <Activity className="animate-spin" size={20} />
                  Analyzing...
                </>
              ) : (
                <>
                  <Activity size={20} />
                  Analyze Crop
                </>
              )}
            </Button>
          </CardContent>
        </Card>

        {/* Analysis Results */}
        {analysis && (
          <div className="results-section" data-testid="results-section">
            <h2 className="results-title">Analysis Results</h2>

            {/* Crop Type */}
            <Card className="result-card crop-card">
              <CardHeader>
                <CardTitle className="card-title">
                  <Leaf size={24} className="card-icon" />
                  Crop Identified
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="card-content" data-testid="crop-type">{analysis.crop_type}</p>
              </CardContent>
            </Card>

            {/* Disease Detection */}
            <Card className="result-card disease-card">
              <CardHeader>
                <CardTitle className="card-title">
                  <Activity size={24} className="card-icon" />
                  Health Status
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="card-content" data-testid="disease-detected">
                  <strong>Condition:</strong> {analysis.disease_detected}
                </p>
                <p className="card-description" data-testid="disease-description">{analysis.disease_description}</p>
              </CardContent>
            </Card>

            {/* Recommendations */}
            <div className="recommendations-grid">
              {/* Pesticide */}
              <Card className="result-card recommendation-card">
                <CardHeader>
                  <CardTitle className="card-title">
                    <Package size={24} className="card-icon" />
                    Pesticide
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="card-description" data-testid="pesticide-recommendation">{analysis.pesticide_recommendation}</p>
                </CardContent>
              </Card>

              {/* Fertilizer */}
              <Card className="result-card recommendation-card">
                <CardHeader>
                  <CardTitle className="card-title">
                    <Sprout size={24} className="card-icon" />
                    Fertilizer
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="card-description" data-testid="fertilizer-recommendation">{analysis.fertilizer_recommendation}</p>
                </CardContent>
              </Card>
            </div>

            {/* Cultivation Guide */}
            <Card className="result-card cultivation-card">
              <CardHeader
                className="cultivation-header"
                onClick={() => setShowCultivationGuide(!showCultivationGuide)}
                data-testid="cultivation-header"
              >
                <CardTitle className="card-title">
                  <Sprout size={24} className="card-icon" />
                  Cultivation Guide
                </CardTitle>
                {showCultivationGuide ? <ChevronUp size={20} /> : <ChevronDown size={20} />}
              </CardHeader>
              {showCultivationGuide && (
                <CardContent>
                  <p className="card-description" data-testid="cultivation-guide">{analysis.cultivation_guide}</p>
                </CardContent>
              )}
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;