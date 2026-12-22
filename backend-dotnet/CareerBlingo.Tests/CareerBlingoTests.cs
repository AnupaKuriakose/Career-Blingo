using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using CareerBlingo.Api.Data;
using CareerBlingo.Api.Dtos;
using CareerBlingo.Api.Services;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace CareerBlingo.Tests;

public class CareerBlingoApiFactory : WebApplicationFactory<Program>, IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"cb_dotnet_test_{Guid.NewGuid():N}.db");

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment("Testing");
        builder.ConfigureAppConfiguration((_, cfg) =>
        {
            cfg.AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["DATABASE_URL"] = "",
                ["AI_PROVIDER"] = "heuristic",
                ["ENABLE_NETWORK_CHECKS"] = "false",
            });
        });

        builder.ConfigureServices(services =>
        {
            var descriptor = services.SingleOrDefault(d => d.ServiceType == typeof(DbContextOptions<AppDbContext>));
            if (descriptor != null) services.Remove(descriptor);
            services.AddDbContext<AppDbContext>(opt => opt.UseSqlite($"Data Source={_dbPath}"));
        });
    }

    protected override void Dispose(bool disposing)
    {
        base.Dispose(disposing);
        if (File.Exists(_dbPath))
        {
            try { File.Delete(_dbPath); } catch { }
        }
    }
}

public class CareerBlingoTests
{
    [Fact]
    public void Sm2Algorithm_ProgressesAndResetsOnLowQuality()
    {
        var now = new DateTime(2026, 12, 1, 12, 0, 0, DateTimeKind.Utc);
        var r1 = SpacedRepetitionService.ComputeSm2(4, 2.5, 0, 0, now);
        Assert.Equal(1, r1.IntervalDays);
        Assert.Equal(1, r1.Repetitions);

        var r2 = SpacedRepetitionService.ComputeSm2(5, r1.EaseFactor, r1.IntervalDays, r1.Repetitions, now);
        Assert.Equal(6, r2.IntervalDays);
        Assert.Equal(2, r2.Repetitions);

        var rFail = SpacedRepetitionService.ComputeSm2(2, r2.EaseFactor, r2.IntervalDays, r2.Repetitions, now);
        Assert.Equal(1, rFail.IntervalDays);
        Assert.Equal(0, rFail.Repetitions);
    }

    [Fact]
    public void EmlParser_DetectsHeaderMismatch()
    {
        var eml = Encoding.UTF8.GetBytes(
            "From: Talent <hr@stripe-careers.com>\r\n" +
            "Reply-To: scammer@gmail.com\r\n" +
            "Subject: Urgent Offer\r\n\r\n" +
            "Reach out on Telegram today for equipment check."
        );
        var doc = DocumentParserService.ParseEmlBytes(eml);
        Assert.Equal("hr@stripe-careers.com", doc.SenderEmail);
        Assert.Equal("scammer@gmail.com", doc.ReplyToEmail);
    }

    [Fact]
    public async Task AnalyzeOutreach_PersistsToCrm_AndReturnsStats()
    {
        using var factory = new CareerBlingoApiFactory();
        var client = factory.CreateClient();

        var loginResp = await client.PostAsJsonAsync("/api/auth/login", new { username = "alex_rivera", password = "blingo123" });
        loginResp.EnsureSuccessStatusCode();
        using var loginJson = await JsonDocument.ParseAsync(await loginResp.Content.ReadAsStreamAsync());
        var token = loginJson.RootElement.GetProperty("access_token").GetString();
        client.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);

        var resp = await client.PostAsJsonAsync("/api/outreach/analyze", new
        {
            raw_content = "Hi, I am John from Apex Staffing. Our end client Capital One is hiring a Senior Python Engineer at $75-$85/hr W2.",
            source_platform = "linkedin",
            sender_email = "john@apexstaffing.com",
            save_to_crm = true
        });
        resp.EnsureSuccessStatusCode();
        var data = await resp.Content.ReadFromJsonAsync<OutreachAnalysisResponseDto>();
        Assert.NotNull(data);
        Assert.Equal("staffing", data!.Extracted.RecruiterType);
        Assert.NotNull(data.OpportunityId);

        var statsResp = await client.GetAsync("/api/crm/stats");
        statsResp.EnsureSuccessStatusCode();
        using var statsJson = await JsonDocument.ParseAsync(await statsResp.Content.ReadAsStreamAsync());
        Assert.Equal(1, statsJson.RootElement.GetProperty("total_opportunities").GetInt32());
    }
}
