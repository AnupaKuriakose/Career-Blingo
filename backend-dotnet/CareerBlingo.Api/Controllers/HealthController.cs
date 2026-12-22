using CareerBlingo.Api.Data;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace CareerBlingo.Api.Controllers;

[ApiController]
[Route("api/[controller]")]
public class HealthController(AppDbContext db) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> Get()
    {
        await db.Database.ExecuteSqlRawAsync("SELECT 1");
        var provider = db.Database.ProviderName ?? "unknown";
        var dialect = provider.Contains("Npgsql", StringComparison.OrdinalIgnoreCase) ? "postgresql" : "sqlite";
        return Ok(new
        {
            status = "ok",
            app = "Career Blingo .NET API",
            version = "0.1.0",
            database_dialect = dialect
        });
    }
}
