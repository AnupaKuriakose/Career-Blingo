using System.Text;
using CareerBlingo.Api.Data;
using CareerBlingo.Api.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.EntityFrameworkCore;
using Microsoft.IdentityModel.Tokens;

var builder = WebApplication.CreateBuilder(args);

// Load variables from ../backend/.env if present so Neon DATABASE_URL and GEMINI_API_KEY work seamlessly.
var envPath = Path.GetFullPath(Path.Combine(builder.Environment.ContentRootPath, "..", "..", "backend", ".env"));
if (!builder.Environment.IsEnvironment("Testing") && File.Exists(envPath))
{
    foreach (var line in File.ReadAllLines(envPath))
    {
        var trimmed = line.Trim();
        if (string.IsNullOrEmpty(trimmed) || trimmed.StartsWith('#') || !trimmed.Contains('=')) continue;
        var idx = trimmed.IndexOf('=');
        var key = trimmed[..idx].Trim();
        var val = trimmed[(idx + 1)..].Trim().Trim('"');
        if (string.IsNullOrEmpty(builder.Configuration[key]))
            builder.Configuration[key] = val;
    }
}

var rawDbUrl = builder.Configuration["DATABASE_URL"];
builder.Services.AddDbContext<AppDbContext>(options =>
{
    if (!string.IsNullOrWhiteSpace(rawDbUrl) && rawDbUrl.Contains("postgres", StringComparison.OrdinalIgnoreCase))
    {
        var connStr = ConvertPostgresUriToNpgsql(rawDbUrl);
        options.UseNpgsql(connStr);
    }
    else
    {
        options.UseSqlite("Data Source=career_blingo_dotnet.db");
    }
});

builder.Services.AddHttpClient();
builder.Services.AddScoped<ForensicsService>();
builder.Services.AddScoped<AiExtractorService>();

var jwtSecret = builder.Configuration["JWT_SECRET"] ?? "career-blingo-dev-jwt-secret-change-in-prod-32chars";
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = false,
            ValidateAudience = false,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret)),
        };
    });
builder.Services.AddAuthorization();

builder.Services.AddControllers();
builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
        policy.WithOrigins("http://localhost:5173", "http://127.0.0.1:5173")
              .AllowAnyHeader()
              .AllowAnyMethod()
              .AllowCredentials());
});

var app = builder.Build();

using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
    db.Database.EnsureCreated();
}

app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.Run();

static string ConvertPostgresUriToNpgsql(string uriString)
{
    var cleaned = uriString.Replace("postgresql+psycopg://", "postgresql://", StringComparison.OrdinalIgnoreCase);
    if (!cleaned.StartsWith("postgres", StringComparison.OrdinalIgnoreCase)) return cleaned;
    var uri = new Uri(cleaned);
    var userInfo = uri.UserInfo.Split(':', 2);
    var user = Uri.UnescapeDataString(userInfo[0]);
    var pass = userInfo.Length > 1 ? Uri.UnescapeDataString(userInfo[1]) : "";
    var db = uri.AbsolutePath.TrimStart('/');
    var port = uri.Port > 0 ? uri.Port : 5432;
    return $"Host={uri.Host};Port={port};Database={db};Username={user};Password={pass};SSL Mode=Require;Trust Server Certificate=true";
}

public partial class Program { }
