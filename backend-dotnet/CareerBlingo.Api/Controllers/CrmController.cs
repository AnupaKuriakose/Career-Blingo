using CareerBlingo.Api.Data;
using CareerBlingo.Api.Dtos;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace CareerBlingo.Api.Controllers;

[Authorize]
[ApiController]
[Route("api/[controller]")]
public class CrmController(AppDbContext db) : ControllerBase
{
    [HttpGet("stats")]
    public async Task<IActionResult> GetStats()
    {
        var byStatus = await db.Opportunities
            .GroupBy(o => o.Status)
            .Select(g => new { Status = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Status, x => x.Count);

        return Ok(new
        {
            total_outreach = await db.OutreachMessages.CountAsync(),
            total_opportunities = await db.Opportunities.CountAsync(),
            total_recruiters = await db.Recruiters.CountAsync(),
            total_companies = await db.Companies.CountAsync(),
            high_risk_count = await db.OutreachMessages.CountAsync(m => m.RiskLevel == "high"),
            duplicate_alerts_count = await db.Opportunities.CountAsync(o => o.DuplicateOfId != null),
            by_status = byStatus
        });
    }

    [HttpGet("opportunities")]
    public async Task<IActionResult> ListOpportunities([FromQuery] string? search, [FromQuery] string? status, [FromQuery] string? risk_level)
    {
        var query = db.Opportunities
            .Include(o => o.Company)
            .Include(o => o.Recruiter)
            .Include(o => o.OutreachMessages)
            .OrderByDescending(o => o.UpdatedAt)
            .AsQueryable();

        if (!string.IsNullOrWhiteSpace(status) && status != "all")
            query = query.Where(o => o.Status == status);

        var rows = await query.ToListAsync();
        var q = search?.Trim().ToLowerInvariant();

        var results = rows.Select(o =>
        {
            var latest = o.OutreachMessages.OrderByDescending(m => m.CreatedAt).FirstOrDefault();
            return new
            {
                id = o.Id,
                title = o.Title,
                employment_type = o.EmploymentType,
                quoted_rate_min = o.QuotedRateMin,
                quoted_rate_max = o.QuotedRateMax,
                rate_unit = o.RateUnit,
                location = o.Location,
                work_mode = o.WorkMode,
                status = o.Status,
                jd_text = o.JdText,
                duplicate_of_id = o.DuplicateOfId,
                follow_up_at = o.FollowUpAt,
                notes = o.Notes,
                created_at = o.CreatedAt,
                updated_at = o.UpdatedAt,
                company = o.Company is null ? null : new { id = o.Company.Id, name = o.Company.Name, official_domain = o.Company.OfficialDomain, notes = o.Company.Notes, created_at = o.Company.CreatedAt },
                recruiter = o.Recruiter is null ? null : new { id = o.Recruiter.Id, name = o.Recruiter.Name, email = o.Recruiter.Email, email_domain = o.Recruiter.EmailDomain, agency_name = o.Recruiter.AgencyName, recruiter_type = o.Recruiter.RecruiterType, linkedin_url = o.Recruiter.LinkedinUrl, notes = o.Recruiter.Notes, created_at = o.Recruiter.CreatedAt },
                latest_trust_score = latest?.TrustScore,
                latest_risk_level = latest?.RiskLevel,
                outreach_count = o.OutreachMessages.Count
            };
        }).Where(item =>
        {
            if (!string.IsNullOrWhiteSpace(risk_level) && risk_level != "all" && item.latest_risk_level != risk_level)
                return false;
            if (!string.IsNullOrWhiteSpace(q))
            {
                var hay = $"{item.title} {item.location} {item.company?.name} {item.recruiter?.name} {item.recruiter?.agency_name} {item.recruiter?.email}".ToLowerInvariant();
                if (!hay.Contains(q)) return false;
            }
            return true;
        });

        return Ok(results);
    }

    [HttpPatch("opportunities/{id:int}")]
    public async Task<IActionResult> UpdateOpportunity(int id, [FromBody] OpportunityUpdateDto dto)
    {
        var opp = await db.Opportunities.Include(o => o.Company).Include(o => o.Recruiter).Include(o => o.OutreachMessages).FirstOrDefaultAsync(o => o.Id == id);
        if (opp is null) return NotFound(new { detail = "Opportunity not found." });

        if (dto.Title is not null) opp.Title = dto.Title;
        if (dto.Status is not null) opp.Status = dto.Status;
        if (dto.Notes is not null) opp.Notes = dto.Notes;
        opp.UpdatedAt = DateTime.UtcNow;
        await db.SaveChangesAsync();

        var latest = opp.OutreachMessages.OrderByDescending(m => m.CreatedAt).FirstOrDefault();
        return Ok(new
        {
            id = opp.Id,
            title = opp.Title,
            status = opp.Status,
            notes = opp.Notes,
            updated_at = opp.UpdatedAt,
            latest_trust_score = latest?.TrustScore,
            latest_risk_level = latest?.RiskLevel,
            outreach_count = opp.OutreachMessages.Count
        });
    }

    [HttpDelete("opportunities/{id:int}")]
    public async Task<IActionResult> DeleteOpportunity(int id)
    {
        var opp = await db.Opportunities.FirstOrDefaultAsync(o => o.Id == id);
        if (opp is null) return NotFound(new { detail = "Opportunity not found." });
        db.Opportunities.Remove(opp);
        await db.SaveChangesAsync();
        return Ok(new { deleted = true, id });
    }
}
