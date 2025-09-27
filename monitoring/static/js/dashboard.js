// Dashboard JavaScript functionality

function dashboard() {
    return {
        status: {
            is_running: false,
            current_stage: 'Idle',
            progress: 0,
            start_time: null,
            logs: [],
            stats: {},
            last_run_results: null
        },
        datasets: [],
        showDatasetModal: false,
        selectedDataset: null,
        websocket: null,
        chart: null,

        init() {
            this.connectWebSocket();
            this.loadDatasets();
            this.initChart();
            this.refreshStatus();
        },

        connectWebSocket() {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const wsUrl = `${protocol}//${window.location.host}/ws`;
            
            this.websocket = new WebSocket(wsUrl);
            
            this.websocket.onmessage = (event) => {
                const data = JSON.parse(event.data);
                this.status = data;
                this.updateChart();
                this.scrollLogsToBottom();
            };
            
            this.websocket.onclose = () => {
                console.log('WebSocket disconnected, attempting to reconnect...');
                setTimeout(() => this.connectWebSocket(), 5000);
            };
            
            this.websocket.onerror = (error) => {
                console.error('WebSocket error:', error);
            };
        },

        async startPipeline() {
            try {
                const response = await fetch('/api/start-pipeline', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    }
                });
                
                if (!response.ok) {
                    const error = await response.json();
                    alert(`Error: ${error.error}`);
                }
            } catch (error) {
                alert(`Error starting pipeline: ${error.message}`);
            }
        },

        async stopPipeline() {
            try {
                const response = await fetch('/api/stop-pipeline', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    }
                });
                
                if (!response.ok) {
                    const error = await response.json();
                    alert(`Error: ${error.error}`);
                }
            } catch (error) {
                alert(`Error stopping pipeline: ${error.message}`);
            }
        },

        async refreshStatus() {
            try {
                const response = await fetch('/api/status');
                this.status = await response.json();
                this.updateChart();
            } catch (error) {
                console.error('Error refreshing status:', error);
            }
        },

        async loadDatasets() {
            try {
                const response = await fetch('/api/datasets');
                this.datasets = await response.json();
            } catch (error) {
                console.error('Error loading datasets:', error);
            }
        },

        async viewDataset(dataset) {
            try {
                const response = await fetch(`/api/dataset/${dataset.name}`);
                const details = await response.json();
                this.selectedDataset = details;
                this.showDatasetModal = true;
            } catch (error) {
                console.error('Error loading dataset details:', error);
                alert(`Error loading dataset: ${error.message}`);
            }
        },

        closeDatasetModal() {
            this.showDatasetModal = false;
            this.selectedDataset = null;
        },

        initChart() {
            const ctx = document.getElementById('statsChart').getContext('2d');
            this.chart = new Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: ['Web Sources', 'PDF Sources', 'Errors'],
                    datasets: [{
                        data: [0, 0, 0],
                        backgroundColor: [
                            '#3B82F6',
                            '#10B981', 
                            '#EF4444'
                        ],
                        borderWidth: 0
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom'
                        },
                        title: {
                            display: true,
                            text: 'Data Sources Processed'
                        }
                    }
                }
            });
        },

        updateChart() {
            if (this.chart && this.status.stats) {
                const stats = this.status.stats;
                this.chart.data.datasets[0].data = [
                    stats.web_sources_scraped || 0,
                    stats.pdfs_processed || 0,
                    stats.total_errors || 0
                ];
                this.chart.update();
            }
        },

        scrollLogsToBottom() {
            this.$nextTick(() => {
                const container = this.$refs.logsContainer;
                if (container) {
                    container.scrollTop = container.scrollHeight;
                }
            });
        },

        formatTime(timestamp) {
            if (!timestamp) return '';
            const date = new Date(timestamp);
            return date.toLocaleTimeString();
        },

        formatFileSize(bytes) {
            if (!bytes) return '0 B';
            const k = 1024;
            const sizes = ['B', 'KB', 'MB', 'GB'];
            const i = Math.floor(Math.log(bytes) / Math.log(k));
            return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
        }
    }
}