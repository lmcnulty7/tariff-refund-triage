// V03 ORIGIN_MISMATCH in C#: flag every entry line whose declared country of origin differs from the origin in the
// client's ERP part master. Same logic as sql/duckdb/30_validation/03_origin_mismatch.sql, run on the Power BI
// star-schema exports instead of the warehouse. All entry-level data is synthetic.
//
// Usage: dotnet run --project csharp/OriginCheck [repo-root]   (default: current directory)
// Reads:  exports/powerbi/fact_entry_line.csv, exports/powerbi/dim_part.csv
// Writes: outputs/exceptions/V03_ORIGIN_MISMATCH_csharp.csv
using System.Globalization;
using System.Text;

var root = args.Length > 0 ? args[0] : Directory.GetCurrentDirectory();
var exports = Path.Combine(root, "exports", "powerbi");
var outPath = Path.Combine(root, "outputs", "exceptions", "V03_ORIGIN_MISMATCH_csharp.csv");

var lines = Csv.Read(Path.Combine(exports, "fact_entry_line.csv"))
    .Select(r => new EntryLine(
        ImporterId: r["importer_id"],
        EntryNumber: r["entry_number"],
        LineNumber: int.Parse(r["line_number"], CultureInfo.InvariantCulture),
        PartKey: r["part_key"],
        CountryOfOrigin: r["country_code"],
        TotalDuty: decimal.Parse(r["total_duty"], NumberStyles.Float, CultureInfo.InvariantCulture)));

var parts = Csv.Read(Path.Combine(exports, "dim_part.csv"))
    .Select(r => new Part(PartKey: r["part_key"], PartNumber: r["part_number"], OriginCountry: r["origin_country"]));

// The check: an inner join on the part key, keep lines whose two origins disagree, shape one exception row each.
var exceptions =
    (from l in lines
     join p in parts on l.PartKey equals p.PartKey
     where l.CountryOfOrigin != p.OriginCountry
     orderby l.ImporterId, l.EntryNumber, l.LineNumber
     select new ExceptionRow(
         CheckId: "V03_ORIGIN_MISMATCH",
         ImporterId: l.ImporterId,
         EntryNumber: l.EntryNumber,
         LineNumber: l.LineNumber,
         PartNumber: p.PartNumber,
         Detail: $"declared {l.CountryOfOrigin}, part master {p.OriginCountry}",
         DutyAtStake: l.TotalDuty))
    .ToList();

Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);
var sb = new StringBuilder("check_id,importer_id,entry_number,line_number,part_number,detail,duty_at_stake\n");
foreach (var e in exceptions)
{
    sb.AppendJoin(',', Csv.Quote(e.CheckId), Csv.Quote(e.ImporterId), Csv.Quote(e.EntryNumber),
        e.LineNumber.ToString(CultureInfo.InvariantCulture), Csv.Quote(e.PartNumber), Csv.Quote(e.Detail),
        e.DutyAtStake.ToString("0.00", CultureInfo.InvariantCulture));
    sb.Append('\n');
}
File.WriteAllText(outPath, sb.ToString());

var byImporter = exceptions.GroupBy(e => e.ImporterId).OrderBy(g => g.Key)
    .Select(g => $"{g.Key} {g.Count()}");
Console.WriteLine($"V03_ORIGIN_MISMATCH (C#): {exceptions.Count} exceptions ({string.Join(", ", byImporter)}), " +
                  $"{exceptions.Sum(e => e.DutyAtStake):N2} duty at stake -> {outPath}");

record EntryLine(string ImporterId, string EntryNumber, int LineNumber, string PartKey, string CountryOfOrigin,
                 decimal TotalDuty);
record Part(string PartKey, string PartNumber, string OriginCountry);
record ExceptionRow(string CheckId, string ImporterId, string EntryNumber, int LineNumber, string PartNumber,
                 string Detail, decimal DutyAtStake);

static class Csv
{
    // Minimal RFC 4180 reader: comma separated, double-quoted fields may contain commas and doubled quotes.
    public static IEnumerable<Dictionary<string, string>> Read(string path)
    {
        using var reader = new StreamReader(path);
        var header = Split(reader.ReadLine() ?? throw new InvalidDataException($"{path} is empty"));
        string? line;
        while ((line = reader.ReadLine()) != null)
        {
            if (line.Length == 0) continue;
            var fields = Split(line);
            var row = new Dictionary<string, string>(header.Count);
            for (var i = 0; i < header.Count; i++) row[header[i]] = i < fields.Count ? fields[i] : "";
            yield return row;
        }
    }

    static List<string> Split(string line)
    {
        var fields = new List<string>();
        var sb = new StringBuilder();
        var inQuotes = false;
        for (var i = 0; i < line.Length; i++)
        {
            var c = line[i];
            if (inQuotes)
            {
                if (c == '"' && i + 1 < line.Length && line[i + 1] == '"') { sb.Append('"'); i++; }
                else if (c == '"') inQuotes = false;
                else sb.Append(c);
            }
            else if (c == '"') inQuotes = true;
            else if (c == ',') { fields.Add(sb.ToString()); sb.Clear(); }
            else sb.Append(c);
        }
        fields.Add(sb.ToString());
        return fields;
    }

    public static string Quote(string s) =>
        s.IndexOfAny(new[] { ',', '"', '\n' }) >= 0 ? "\"" + s.Replace("\"", "\"\"") + "\"" : s;
}
