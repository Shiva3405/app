import { useState, useEffect } from "react";
import "@/App.css";
import { Upload, Leaf, Activity, Package, Sprout, ChevronDown, ChevronUp, User, LogOut, History } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { toast } from "sonner";
import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;
const AUTH_URL = "https://auth.emergentagent.com";

function App() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState(null);
  const [showCultivationGuide, setShowCultivationGuide] = useState(false);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showHistory, setShowHistory] = useState(false);
  const [history, setHistory] = useState([]);

  useEffect(() => {
    // Check for session_id in URL fragment
    const hash = window.location.hash;
    if (hash.includes('session_id=')) {
      const sessionId = hash.split('session_id=')[1].split('&')[0];
      handleSessionId(sessionId);
      // Clean URL
      window.history.replaceState(null, '', window.location.pathname);
    } else {
      // Check existing session
      checkAuth();
    }
  }, []);

  const handleSessionId = async (sessionId) => {
    try {
      const response = await axios.post(`${API}/auth/session`, { session_id: sessionId });
      setUser(response.data);
      toast.success(`Welcome, ${response.data.name}!`);
    } catch (error) {
      console.error('Session creation error:', error);
      toast.error('Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const checkAuth = async () => {
    try {
      const response = await axios.get(`${API}/auth/me`, { withCredentials: true });
      setUser(response.data);
    } catch (error) {
      // Not authenticated - that's okay
    } finally {
      setLoading(false);
    }
  };

  const handleLogin = () => {
    const redirectUrl = encodeURIComponent(window.location.origin);
    window.location.href = `${AUTH_URL}/?redirect=${redirectUrl}`;
  };

  const handleLogout = async () => {
    try {
      await axios.post(`${API}/auth/logout`, {}, { withCredentials: true });
      setUser(null);
      toast.success('Logged out successfully');
    } catch (error) {
      console.error('Logout error:', error);
      toast.error('Logout failed');
    }
  };

  const fetchHistory = async () => {
    try {
      const response = await axios.get(`${API}/analysis-history`, { withCredentials: true });
      setHistory(response.data);
      setShowHistory(true);
    } catch (error) {
      console.error('History fetch error:', error);
      toast.error('Failed to fetch history');
    }
  };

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
        withCredentials: true,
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

  if (loading) {
    return (
      <div className="App">
        <div className="loading-container">
          <Activity className="animate-spin" size={48} />
          <p>Loading...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="App">
      {/* Header */}
      <header className="app-header">
        <div className="header-content">
          <div className="logo">
            <Leaf size={32} />
            <span>AgroVision AI</span>
          </div>
          <div className="header-actions">
            {user ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" className="profile-button" data-testid="profile-menu">
                    <Avatar className="avatar-small">
                      <AvatarImage src={user.picture} alt={user.name} />
                      <AvatarFallback>{user.name.charAt(0)}</AvatarFallback>
                    </Avatar>
                    <span className="user-name">{user.name}</span>
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="profile-dropdown">
                  <DropdownMenuLabel>
                    <div className="profile-info">
                      <p className="profile-name">{user.name}</p>
                      <p className="profile-email">{user.email}</p>
                    </div>
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={fetchHistory} data-testid="history-button">
                    <History size={16} />
                    <span>Analysis History</span>
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={handleLogout} data-testid="logout-button">
                    <LogOut size={16} />
                    <span>Logout</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : (
              <Button onClick={handleLogin} className="login-button" data-testid="login-button">
                <User size={20} />
                Continue with Google
              </Button>
            )}
          </div>
        </div>
      </header>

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

      {/* History Dialog */}
      <Dialog open={showHistory} onOpenChange={setShowHistory}>
        <DialogContent className="history-dialog">
          <DialogHeader>
            <DialogTitle>Analysis History</DialogTitle>
            <DialogDescription>
              Your recent crop analyses
            </DialogDescription>
          </DialogHeader>
          <div className="history-list">
            {history.length === 0 ? (
              <p className="no-history">No analysis history yet</p>
            ) : (
              history.map((item, index) => (
                <Card key={index} className="history-item">
                  <CardContent>
                    <div className="history-header">
                      <h4>{item.crop_type}</h4>
                      <span className="history-date">
                        {new Date(item.timestamp).toLocaleDateString()}
                      </span>
                    </div>
                    <p className="history-disease">{item.disease_detected}</p>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default App;