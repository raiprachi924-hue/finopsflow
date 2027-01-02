{{ config(materialized='table') }}

with billing as (

    select *
    from {{ ref('stg_business_unit_billing') }}

),

business_unit_mapping as (

    select *
    from {{ ref('business_unit_mapping') }}

),

mapped_billing as (

    select
        billing.*,

        mapping.business_unit_id
            as mapped_business_unit_id,

        mapping.business_unit_name
            as mapped_business_unit_name,

        mapping.mapping_method
            as mapped_allocation_method

    from billing

    left join business_unit_mapping as mapping

        on billing.provider_name
           = mapping.provider_name

        and billing.billing_account_id
            = mapping.billing_account_id

        and billing.sub_account_id
            = mapping.sub_account_id

),

allocated_billing as (

    select
        *,

        case

            when mapped_business_unit_id is not null
                then mapped_business_unit_id

            when provider_name is not null
                and billing_account_id is not null
                and sub_account_id is not null

                then 'bu_' || sha256(
                    cast(
                        to_json(
                            list_value(
                                provider_name,
                                billing_account_id,
                                sub_account_id
                            )
                        ) as varchar
                    )
                )

            when billing_account_id is not null

                then 'account_' || sha256(
                    cast(
                        to_json(
                            list_value(
                                provider_name,
                                billing_account_id
                            )
                        ) as varchar
                    )
                )

            else 'unallocated'

        end as business_unit_id,

        case

            when mapped_business_unit_name is not null
                then mapped_business_unit_name

            when provider_name is not null
                and billing_account_id is not null
                and sub_account_id is not null

                then 'Sub-account ' || sub_account_id
                    || ' (' || provider_name
                    || ', account ' || billing_account_id
                    || ')'

            when billing_account_id is not null

                then 'Billing account '
                    || billing_account_id
                    || ' ('
                    || coalesce(
                        provider_name,
                        'Unknown provider'
                    )
                    || ')'

            else 'Unallocated'

        end as business_unit_name,

        case

            when mapped_business_unit_id is not null
                then coalesce(
                    mapped_allocation_method,
                    'configured_mapping'
                )

            when provider_name is not null
                and billing_account_id is not null
                and sub_account_id is not null
                then 'sub_account_fallback'

            when billing_account_id is not null
                then 'billing_account_fallback'

            else 'unallocated'

        end as allocation_method

    from mapped_billing

)

select

    * exclude (
        mapped_business_unit_id,
        mapped_business_unit_name,
        mapped_allocation_method
    ),

    case
        when effective_cost > 0
            then effective_cost

        when effective_cost is not null
            then cast(0 as decimal(28, 11))

        else null

    end as positive_effective_cost,

    case
        when effective_cost < 0
            then -effective_cost

        when effective_cost is not null
            then cast(0 as decimal(28, 11))

        else null

    end as credit_cost_magnitude,

    case
        when resource_id is null
            then 'missing_resource'

        else 'identified_resource'

    end as resource_status

from allocated_billing