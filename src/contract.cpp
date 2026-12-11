#include "contract.hpp"

#include "duckdb/catalog/catalog.hpp"
#include "duckdb/catalog/catalog_entry/schema_catalog_entry.hpp"
#include "duckdb/main/extension/extension_loader.hpp"
#include "duckdb/parser/parsed_data/create_scalar_function_info.hpp"
#include "duckdb/parser/parsed_data/create_aggregate_function_info.hpp"
#include "duckdb/parser/parsed_data/create_table_function_info.hpp"
#include "duckdb/catalog/catalog_entry/scalar_function_catalog_entry.hpp"
#include "duckdb/catalog/catalog_entry/aggregate_function_catalog_entry.hpp"
#include "duckdb/catalog/catalog_entry/table_function_catalog_entry.hpp"
#include "duckdb/transaction/meta_transaction.hpp"
#include "duckdb_compat.hpp"

#include <functional>

namespace duckdb {

// Same tagging pass as anofox-statistics' src/contract.cpp, so the family
// behaves alike whichever extension loads first.

static constexpr CatalogType FUNCTION_CATALOG_TYPES[] = {
    CatalogType::SCALAR_FUNCTION_ENTRY, CatalogType::AGGREGATE_FUNCTION_ENTRY, CatalogType::TABLE_FUNCTION_ENTRY,
    CatalogType::MACRO_ENTRY, CatalogType::TABLE_MACRO_ENTRY};

// Contract producers: function name -> output schema. A function is listed only
// once its output carries every required column of its schema;
// test/sql/correctness/contract.test checks each one. Not (yet) listed: the
// conformal outputs (their date column is literally `date_col`, no ds/x/period),
// the wide one-metric macros (ts_metrics_by is their summary form) and the
// list-returning producers (their *_long_by companions are listed instead).
// clang-format off
static const struct {
    const char *name;
    const char *output;
} CONTRACT_PRODUCERS[] = {
    {"ts_forecast_by", "prediction"}, {"ts_forecast_exog_by", "prediction"},
    {"ts_forecast_ensemble_by", "prediction"}, {"ts_forecast_panel_by", "prediction"},
    {"ts_forecast_var_by", "prediction"}, {"ts_cv_forecast_by", "prediction"},
    {"ts_adf_by", "test"}, {"ts_kpss_by", "test"}, {"ts_ljung_box_by", "test"},
    {"ts_jarque_bera_by", "test"}, {"ts_durbin_watson_by", "test"},
    {"ts_metrics_by", "summary"},
    {"ts_detect_changepoints_events_by", "events"}, {"ts_detect_peaks_long_by", "events"},
    {"ts_mstl_decomposition_long_by", "decomposition"}, {"ts_detrend_long_by", "decomposition"},
    {"ts_forecast_explain_long_by", "decomposition"},
    {"ts_forecast_fitted_by", "obs"},
    {"ts_cv_folds_by", "cv"},
    {nullptr, nullptr}
};
// clang-format on

static SchemaCatalogEntry &SystemMainSchema(ExtensionLoader &loader) {
    auto &db = loader.GetDatabaseInstance();
    return Catalog::GetSystemCatalog(db).GetSchema(CatalogTransaction::GetSystemTransaction(db), DEFAULT_SCHEMA);
}

case_insensitive_set_t SnapshotSystemFunctionNames(ExtensionLoader &loader) {
    case_insensitive_set_t names;
    auto &schema = SystemMainSchema(loader);
    for (auto type : FUNCTION_CATALOG_TYPES) {
        schema.Scan(type, [&](CatalogEntry &entry) { names.insert(NameOf(entry)); });
    }
    return names;
}

static void ContractVersionFunction(DataChunk &args, ExpressionState &state, Vector &result) {
    result.SetVectorType(VectorType::CONSTANT_VECTOR);
    ConstantVector::GetData<string_t>(result)[0] = StringVector::AddString(result, ANOFOX_CONTRACT_VERSION);
}

void RegisterContractVersionFunction(ExtensionLoader &loader, const case_insensitive_set_t &preexisting) {
    if (preexisting.find("anofox_contract_version") != preexisting.end()) {
        return;
    }
    ScalarFunction func("anofox_contract_version", {}, LogicalType::VARCHAR, ContractVersionFunction);
    CreateScalarFunctionInfo info(func);
    FunctionDescription desc;
    desc.description = "Returns the version of the anofox integration contract (output schemas and "
                       "duckdb_functions() tags) this extension implements.";
    desc.examples = {"anofox_contract_version()"};
    desc.categories = {"metadata"};
    info.descriptions.push_back(std::move(desc));
    loader.RegisterFunction(std::move(info));
}

static bool IsOwnFunctionName(const string &name) {
    return StringUtil::StartsWith(name, "ts_") || StringUtil::StartsWith(name, "_ts_") ||
           StringUtil::StartsWith(name, "anofox_fcst_");
}

// Every public ts_* function also exists as anofox_fcst_ts_* (Dual Registration,
// docs/api/00-api-design.md). Table macros get theirs in RegisterTsTableMacros; this
// pass adds the alias for any scalar, aggregate or table function registered without
// one, so a new function cannot miss it (#329).
// A FunctionSet holds functions by value on DuckDB 1.5 and as shared_ptr<const F> on 2.0.
template <class F>
static const F &FunctionOf(const F &f) {
    return f;
}
template <class F>
static const F &FunctionOf(const shared_ptr<const F> &f) {
    return *f;
}

template <class ENTRY, class SET, class INFO>
static void CollectAlias(CatalogEntry &entry, vector<std::function<void(ExtensionLoader &)>> &infos) {
    auto &fn = entry.Cast<ENTRY>();
    string alias = "anofox_fcst_" + string(NameOf(entry));
    SET set(AsDuckName(alias));
    for (auto &f : fn.functions.functions) {
        auto copy = FunctionOf(f);
        copy.name = AsDuckName(alias);
        set.AddFunction(std::move(copy));
    }
    auto info = make_shared_ptr<INFO>(std::move(set));
    info->alias_of = fn.name;
    info->descriptions = fn.descriptions;
    infos.push_back([info](ExtensionLoader &loader) { loader.RegisterFunction(*info); });
}

void RegisterMissingAliases(ExtensionLoader &loader) {
    auto &schema = SystemMainSchema(loader);
    case_insensitive_set_t names;
    for (auto type : FUNCTION_CATALOG_TYPES) {
        schema.Scan(type, [&](CatalogEntry &entry) { names.insert(NameOf(entry)); });
    }
    vector<std::function<void(ExtensionLoader &)>> infos;
    case_insensitive_set_t seen;
    // Scan(type) visits the shared function set, so dispatch on the entry's own type.
    for (auto scan_type : FUNCTION_CATALOG_TYPES) {
        schema.Scan(scan_type, [&](CatalogEntry &entry) {
            string name = NameOf(entry);
            if (!StringUtil::StartsWith(name, "ts_") || names.count("anofox_fcst_" + name) || !seen.insert(name).second) {
                return;
            }
            switch (entry.type) {
            case CatalogType::SCALAR_FUNCTION_ENTRY:
                CollectAlias<ScalarFunctionCatalogEntry, ScalarFunctionSet, CreateScalarFunctionInfo>(entry, infos);
                break;
            case CatalogType::AGGREGATE_FUNCTION_ENTRY:
                CollectAlias<AggregateFunctionCatalogEntry, AggregateFunctionSet, CreateAggregateFunctionInfo>(entry,
                                                                                                             infos);
                break;
            case CatalogType::TABLE_FUNCTION_ENTRY:
                CollectAlias<TableFunctionCatalogEntry, TableFunctionSet, CreateTableFunctionInfo>(entry, infos);
                break;
            default:
                break;
            }
        });
    }
    for (auto &register_alias : infos) {
        register_alias(loader);
    }
}

void ApplyContractTags(ExtensionLoader &loader, const case_insensitive_set_t &preexisting) {
    case_insensitive_map_t<string> outputs;
    for (idx_t i = 0; CONTRACT_PRODUCERS[i].name != nullptr; i++) {
        outputs[CONTRACT_PRODUCERS[i].name] = CONTRACT_PRODUCERS[i].output;
    }
    auto &schema = SystemMainSchema(loader);
    for (auto type : FUNCTION_CATALOG_TYPES) {
        schema.Scan(type, [&](CatalogEntry &entry) {
            // anofox_contract_version() is shared by the whole anofox family;
            // whichever extension loads first registers it, untagged.
            if (preexisting.find(NameOf(entry)) != preexisting.end() || NameOf(entry) == "anofox_contract_version") {
                return;
            }
            // Only this extension's own names: on DuckDB 2.0 the linked json extension
            // registers its functions after the snapshot too (#328).
            if (!IsOwnFunctionName(NameOf(entry))) {
                return;
            }
            entry.tags["anofox.family"] = "forecast";
            auto output = outputs.find(NameOf(entry));
            if (output != outputs.end()) {
                entry.tags["anofox.contract"] = ANOFOX_CONTRACT_VERSION;
                entry.tags["anofox.output"] = output->second;
            }
        });
    }
}

} // namespace duckdb
