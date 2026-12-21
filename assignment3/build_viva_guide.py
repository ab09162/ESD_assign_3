"""Build a beginner-friendly, clickable PDF walkthrough for Assignment 3."""
from pathlib import Path
from urllib.parse import quote

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, PageBreak, Spacer, Table, TableStyle
)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf" / "Assignment-3-Viva-Guide.pdf"
OUTPUT.parent.mkdir(parents=True, exist_ok=True)

INK = colors.HexColor("#17324D")
BLUE = colors.HexColor("#145C9E")
PALE = colors.HexColor("#EAF2F8")
GRAY = colors.HexColor("#4B5563")
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=25, leading=30, textColor=INK, alignment=TA_CENTER, spaceAfter=12))
styles.add(ParagraphStyle(name="Deck", parent=styles["Normal"], fontSize=13, leading=18, textColor=GRAY, alignment=TA_CENTER, spaceAfter=14))
styles.add(ParagraphStyle(name="H1x", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=INK, spaceBefore=4, spaceAfter=10, keepWithNext=True))
styles.add(ParagraphStyle(name="H2x", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=BLUE, spaceBefore=8, spaceAfter=4, keepWithNext=True))
styles.add(ParagraphStyle(name="Bodyx", parent=styles["BodyText"], fontSize=10.5, leading=15, textColor=INK, spaceAfter=6))
styles.add(ParagraphStyle(name="Smallx", parent=styles["BodyText"], fontSize=9, leading=12, textColor=GRAY, spaceAfter=4))
styles.add(ParagraphStyle(name="Boxx", parent=styles["BodyText"], fontSize=10.5, leading=15, textColor=INK, backColor=PALE, borderColor=colors.HexColor("#C4D8E8"), borderWidth=.6, borderPadding=8, spaceBefore=4, spaceAfter=8))
styles.add(ParagraphStyle(name="Centerx", parent=styles["BodyText"], fontSize=10, leading=15, alignment=TA_CENTER, textColor=INK))

def p(text, style="Bodyx"):
    return Paragraph(text, styles[style])

def local(path):
    return "file:///" + quote(str(ROOT / path).replace("\\", "/"), safe=":/")

def link(label, target):
    return f'<link href="{target}" color="#145C9E"><u>{label}</u></link>'

def code(label, path):
    return link(label, local(path))

class GuideDoc(BaseDocTemplate):
    def __init__(self, filename):
        super().__init__(filename, pagesize=letter, leftMargin=.62*inch, rightMargin=.62*inch, topMargin=.62*inch, bottomMargin=.55*inch, title="Assignment 3 Viva Guide", author="Coursework study guide")
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="normal")
        self.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=self.draw_page)])

    def draw_page(self, canvas, doc):
        canvas.saveState()
        w, h = letter
        canvas.setStrokeColor(colors.HexColor("#D7E1EA"))
        canvas.line(self.leftMargin, h-.42*inch, w-self.rightMargin, h-.42*inch)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(GRAY)
        canvas.drawString(self.leftMargin, h-.32*inch, "ENTERPRISE SOFTWARE DEVELOPMENT  |  ASSIGNMENT 3")
        canvas.line(self.leftMargin, .38*inch, w-self.rightMargin, .38*inch)
        canvas.drawString(self.leftMargin, .23*inch, "Simple demo notes. Use your real results when you speak.")
        canvas.drawRightString(w-self.rightMargin, .23*inch, f"Page {doc.page}")
        canvas.restoreState()

story = []
story += [Spacer(1, .35*inch), p("ASSIGNMENT 3", "CoverTitle"), p("The very simple Envoy, replicas, and viva guide", "Deck")]
story += [p("<b>One sentence to remember</b><br/>Envoy is the front door. It sends each HTTP request or gRPC call to one of three matching copies of the booking service, while the copies share one database.", "Boxx")]
story += [p("The assignment asks you to compare how traffic is split and show proof in Grafana, Prometheus, and logs. This guide explains where to click, what to point at, and what the basic words mean.")]
story += [p("Your quick links", "H1x")]
for label, url in [
    ("Swagger API page (HTTP)", "http://localhost:8100/docs"),
    ("Grafana replica dashboard", "http://localhost:3001/d/assignment3-balancing/assignment-3-replica-load-balancing"),
    ("Prometheus targets", "http://localhost:9091/targets"),
    ("Kibana log search", "http://localhost:5602"),
]:
    story.append(p("- " + link(label, url), "Bodyx"))
story += [p("What is what?", "H1x")]
data = [
    [p("Word", "H2x"), p("Plain meaning", "H2x")],
    [p("Replica", "Bodyx"), p("Another copy of the same server program.")],
    [p("Load balancing", "Bodyx"), p("Sharing requests among server copies.")],
    [p("Metric", "Bodyx"), p("A number counted over time, such as requests per second.")],
    [p("Trace ID", "Bodyx"), p("A request's tracking tag, used to find the same call in different logs.")],
]
t = Table(data, colWidths=[1.35*inch, 5.6*inch], repeatRows=1)
t.setStyle(TableStyle([("BACKGROUND", (0,0),(-1,0),PALE), ("GRID",(0,0),(-1,-1),.4,colors.HexColor("#D7E1EA")), ("VALIGN",(0,0),(-1,-1),"TOP"), ("LEFTPADDING",(0,0),(-1,-1),7), ("RIGHTPADDING",(0,0),(-1,-1),7), ("TOPPADDING",(0,0),(-1,-1),5), ("BOTTOMPADDING",(0,0),(-1,-1),4)]))
story += [t, PageBreak()]

story += [p("Demo order: what to show the professor", "H1x")]
story += [p("0. Start the stack", "H2x"), p("In PowerShell, open the project folder. Show `docker compose ps` when the services are healthy. The default setup is the baseline: A receives traffic; B and C are alive but waiting.", "Bodyx")]
story += [p(code("Open the README run steps", "README.md") + "  |  " + code("See the Compose services", "docker-compose.yml"))]
story += [p("1. Show the application", "H2x"), p("Open Swagger and point to GET /bookings. That is the HTTP operation the workload repeats. Explain: 'This is a read, so it doesn't change the booking data.'", "Bodyx")]
story += [p("Open: " + link("Swagger UI", "http://localhost:8100/docs") + "  |  Code: " + code("HTTP routes", "app/api/routes.py"))]
story += [p("2. Run the baseline workload", "H2x"), p("Run the HTTP load command, then the gRPC load command. Each sends calls at a steady rate and collects replies afterward. The printed result shows target rate, actual send rate, sent count, successes, failures, status and p95.", "Bodyx")]
story += [p("Say: 'At baseline, Envoy only knows A, so A should handle all the work. B and C are running, but aren't in the destination list.'")]
story += [p("Code: " + code("A-only Envoy file", "observability/envoy/baseline.yaml") + "  |  " + code("Fixed-rate client", "assignment3/loadgen.py"))]
story += [p("3. Show metrics directly from each copy", "H2x"), p("Open Prometheus Targets. There should be separate HTTP and gRPC targets for A, B and C, plus Envoy. Each target goes straight to that service; it does not pass through Envoy's public route.", "Bodyx")]
story += [p("Open: " + link("Prometheus Targets", "http://localhost:9091/targets") + "  |  Config: " + code("Scrape targets", "observability/prometheus/prometheus.yml"))]
story += [p("4. Turn on equal round robin", "H2x"), p("Select the `round_robin` Envoy config and recreate Envoy. Run the same HTTP and gRPC workloads again. On the dashboard, point at the three share lines/bars. With equal replicas and enough calls, each should be near one third.", "Bodyx")]
story += [p("Say: 'Round robin gives the next request to the next healthy server in turn. Small differences happen because I measured a finite time window.'")]
story += [p("Open: " + link("Grafana dashboard", "http://localhost:3001/d/assignment3-balancing/assignment-3-replica-load-balancing") + "  |  File: " + code("Dashboard panels and queries", "observability/grafana/dashboards/assignment3-load-balancing.json"))]
story += [PageBreak()]

story += [p("Experiments in easy words", "H1x")]
story += [p("Weighted round robin", "H2x"), p("Set weights A:B:C to 2:1:1 and repeat the workload. A gets about two turns for every one turn to B and C. The comparison target is 50%, 25%, 25%. A bigger weight changes who gets requests; it does not make A faster or give it more CPU.")]
story += [p("Least request with slow B", "H2x"), p("Restore equal weights and add a fixed 500 ms wait to B. Run once with round robin, then once with least request using the same traffic. Round robin keeps rotating to B. Least request prefers a server with fewer requests currently in progress. Show B's share, active requests and the client p95.")]
story += [p("Failure and recovery", "H2x"), p("With no delay and round robin restored, start traffic and stop B's HTTP and gRPC containers. Envoy checks health every 2 seconds and removes a destination after 2 failed checks. Restart B and watch it return after 2 successful checks. Record the real times and client errors; settings predict the general timing, but the charts and stopwatch are the evidence.")]
story += [p("Click these config files", "H2x"), p(code("Equal round robin", "observability/envoy/round_robin.yaml") + "  |  " + code("Weighted 2:1:1", "observability/envoy/weighted.yaml") + "  |  " + code("Least request", "observability/envoy/least_request.yaml"))]
story += [p("How the dashboard speaks", "H1x")]
story += [p("Request rate = calls each second. Share = that server's part of the total. Active requests = calls currently being handled. p50 = the middle response time. p95 = 95 out of 100 calls finished at or below that time. Error rate = calls with a failure status. The dashboard uses a 1-minute window for p50/p95.", "Boxx")]
story += [p("Metrics code: " + code("HTTP counts and timings", "app/observability/metrics.py") + "  |  " + code("gRPC counts and timings", "assignment2/grpc_server.py"))]
story += [p("Log tracking", "H2x"), p("Each request gets a trace ID. Envoy writes the chosen server address, while the backend writes its replica name. Search the same trace ID in Kibana and show both events. That proves where the request went.")]
story += [p("Open: " + link("Kibana", "http://localhost:5602") + "  |  " + code("Filebeat input", "observability/filebeat/filebeat.yml") + "  |  " + code("Request logging", "app/observability/middleware.py"))]
story += [PageBreak()]

story += [p("Simple answers for viva questions", "H1x")]
qa = [
    ("Why use Envoy?", "It is a proxy in front of my servers. It chooses which healthy copy gets the request and records what happened."),
    ("How can gRPC spread over one connection?", "Envoy speaks HTTP/2 to the client and to the gRPC server. It can see each gRPC call inside the connection and choose a backend for each call."),
    ("Where is booking data kept?", "In one PostgreSQL database shared by all copies. That way, every copy sees the same bookings and duplicate-prevention rules."),
    ("Where is the rate-limit counter kept?", "In each app process's memory. This means each replica has its own counter. A shared cache would make the quota consistent across replicas."),
    ("Why do Prometheus and logs both exist?", "Prometheus is good for trends and totals. Logs are good for following one particular request."),
    ("What happens if Envoy stops?", "Both client entry points stop working, even if the backend copies and database are healthy. Multiple Envoy copies behind a health-checked front door would improve this."),
    ("Which policy would you pick?", "For similar servers, equal round robin is simple. If one server is slower or has more active work, least request may help. I will choose using the results I measured."),
]
for question, answer in qa:
    story += [p(question, "H2x"), p(answer, "Bodyx")]
story += [p("A useful safe sentence", "H1x"), p("'The expected result is ____. In my actual run, I measured ____. The dashboard query/log search that supports it is ____.' Fill in each blank from the run you really performed. Do not present an expected share as an observation.", "Boxx")]
story += [p("Code map", "H1x")]
code_links = [
    ("Compose: services, ports, and replicas", "docker-compose.yml"),
    ("A2 HTTP booking route", "app/api/routes.py"),
    ("HTTP request ID, metrics and logs", "app/observability/middleware.py"),
    ("gRPC handler and metrics", "assignment2/grpc_server.py"),
    ("Envoy's starting configuration", "observability/envoy/baseline.yaml"),
    ("Prometheus direct scrape list", "observability/prometheus/prometheus.yml"),
    ("Grafana dashboard JSON", "observability/grafana/dashboards/assignment3-load-balancing.json"),
    ("Open-loop workload generator", "assignment3/loadgen.py"),
    ("Report and results table", "assignment3/report.md"),
]
rows = []
for i in range(0, len(code_links), 2):
    left = "- " + code(*code_links[i])
    right = "- " + code(*code_links[i + 1]) if i + 1 < len(code_links) else ""
    rows.append([p(left, "Smallx"), p(right, "Smallx")])
map_table = Table(rows, colWidths=[3.45*inch, 3.45*inch])
map_table.setStyle(TableStyle([("VALIGN", (0,0),(-1,-1),"TOP"), ("LEFTPADDING",(0,0),(-1,-1),3), ("RIGHTPADDING",(0,0),(-1,-1),3), ("TOPPADDING",(0,0),(-1,-1),2), ("BOTTOMPADDING",(0,0),(-1,-1),2)]))
story.append(map_table)
story += [Spacer(1, 4), p("Tip: open the source links on the same computer where this folder is saved. Browser links open the local services when Docker is running.", "Smallx")]

GuideDoc(str(OUTPUT)).build(story)
print(OUTPUT)
