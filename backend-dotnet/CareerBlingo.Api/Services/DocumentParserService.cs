using System.Text;
using System.Text.RegularExpressions;
using MimeKit;
using UglyToad.PdfPig;

namespace CareerBlingo.Api.Services;

public class ParsedDocument
{
    public string InputType { get; set; } = "paste";
    public string RawContent { get; set; } = string.Empty;
    public string BodyText { get; set; } = string.Empty;
    public string? Subject { get; set; }
    public string? SenderName { get; set; }
    public string? SenderEmail { get; set; }
    public string? ReplyToEmail { get; set; }
    public string? ReturnPathEmail { get; set; }
    public string? AuthenticationResults { get; set; }
    public string? ReceivedSpf { get; set; }
    public bool HasDkimSignature { get; set; }
    public Dictionary<string, string> Headers { get; set; } = new();
}

public static partial class DocumentParserService
{
    [GeneratedRegex(@"[\w.+-]+@[\w-]+\.[\w.-]+")]
    private static partial Regex EmailRegex();

    [GeneratedRegex(@"^(From|Return-Path|Received|Subject|Reply-To):", RegexOptions.IgnoreCase)]
    private static partial Regex Rfc822StartRegex();

    [GeneratedRegex(@"<[^>]+>")]
    private static partial Regex HtmlTagRegex();

    public static ParsedDocument ParseEmlBytes(byte[] bytes)
    {
        using var ms = new MemoryStream(bytes);
        var message = MimeMessage.Load(ms);
        return BuildFromMimeMessage(message, "eml", Encoding.UTF8.GetString(bytes));
    }

    public static ParsedDocument ParsePdfBytes(byte[] bytes)
    {
        using var ms = new MemoryStream(bytes);
        using var pdf = PdfDocument.Open(ms);
        var sb = new StringBuilder();
        foreach (var page in pdf.GetPages())
        {
            if (!string.IsNullOrWhiteSpace(page.Text))
                sb.AppendLine(page.Text.Trim());
        }

        var text = sb.ToString().Trim();
        if (string.IsNullOrWhiteSpace(text))
            throw new InvalidOperationException("Could not extract readable text from the uploaded PDF.");

        var emailMatch = EmailRegex().Match(text);
        return new ParsedDocument
        {
            InputType = "pdf",
            RawContent = text,
            BodyText = text,
            SenderEmail = emailMatch.Success ? emailMatch.Value.ToLowerInvariant() : null,
        };
    }

    public static ParsedDocument ParsePastedText(string rawContent, string? subject = null, string? senderEmail = null)
    {
        if (Rfc822StartRegex().IsMatch(rawContent.TrimStart()))
        {
            using var ms = new MemoryStream(Encoding.UTF8.GetBytes(rawContent));
            var message = MimeMessage.Load(ms);
            var doc = BuildFromMimeMessage(message, "paste", rawContent);
            if (!string.IsNullOrWhiteSpace(subject) && string.IsNullOrWhiteSpace(doc.Subject))
                doc.Subject = subject;
            if (!string.IsNullOrWhiteSpace(senderEmail) && string.IsNullOrWhiteSpace(doc.SenderEmail))
                doc.SenderEmail = senderEmail.Trim().ToLowerInvariant();
            return doc;
        }

        var detected = !string.IsNullOrWhiteSpace(senderEmail)
            ? senderEmail.Trim().ToLowerInvariant()
            : null;
        if (detected is null)
        {
            var m = EmailRegex().Match(rawContent);
            if (m.Success) detected = m.Value.ToLowerInvariant();
        }

        return new ParsedDocument
        {
            InputType = "paste",
            RawContent = rawContent,
            BodyText = rawContent.Trim(),
            Subject = subject,
            SenderEmail = detected,
        };
    }

    private static ParsedDocument BuildFromMimeMessage(MimeMessage msg, string inputType, string rawContent)
    {
        var from = msg.From.Mailboxes.FirstOrDefault();
        var replyTo = msg.ReplyTo.Mailboxes.FirstOrDefault();
        var returnPath = msg.Headers[HeaderId.ReturnPath];

        var headers = new Dictionary<string, string>();
        foreach (var h in new[] { "From", "Reply-To", "Return-Path", "Subject", "Date", "Authentication-Results", "Received-SPF" })
        {
            var val = msg.Headers[h];
            if (!string.IsNullOrWhiteSpace(val))
                headers[h] = val;
        }

        var body = !string.IsNullOrWhiteSpace(msg.TextBody)
            ? msg.TextBody.Trim()
            : (!string.IsNullOrWhiteSpace(msg.HtmlBody) ? HtmlTagRegex().Replace(msg.HtmlBody, " ").Trim() : rawContent);

        string? returnPathEmail = null;
        if (!string.IsNullOrWhiteSpace(returnPath))
        {
            var m = EmailRegex().Match(returnPath);
            if (m.Success) returnPathEmail = m.Value.ToLowerInvariant();
        }

        return new ParsedDocument
        {
            InputType = inputType,
            RawContent = rawContent,
            BodyText = string.IsNullOrWhiteSpace(body) ? rawContent : body,
            Subject = msg.Subject,
            SenderName = string.IsNullOrWhiteSpace(from?.Name) ? null : from.Name.Trim(),
            SenderEmail = from?.Address?.Trim().ToLowerInvariant(),
            ReplyToEmail = replyTo?.Address?.Trim().ToLowerInvariant(),
            ReturnPathEmail = returnPathEmail,
            AuthenticationResults = msg.Headers["Authentication-Results"],
            ReceivedSpf = msg.Headers["Received-SPF"],
            HasDkimSignature = msg.Headers.Contains(HeaderId.DkimSignature),
            Headers = headers,
        };
    }
}
